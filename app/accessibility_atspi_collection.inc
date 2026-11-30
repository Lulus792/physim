/* Orca searches the document's Collection for tables and links. Query the same
 * immutable semantic tree as Accessible, including offscreen/virtual cells;
 * never substitute the bounded visible-control catalogue for that tree.
 * Contract: at-spi2-core/xml/Collection.xml, canonical descendant GetMatches.
 * Relative/flow/tab searches have no implemented contract here and report
 * NotSupported instead of silently returning misleading canonical results. */
static const char *collection_xml =
    "<interface name='org.a11y.atspi.Collection'><property name='version' type='u' access='read'/>"
    "<method name='GetMatches'><arg type='(aiia{ss}iaiiasib)' direction='in'/>"
    "<arg type='u' direction='in'/><arg type='i' direction='in'/><arg type='b' direction='in'/>"
    "<arg type='a(so)' direction='out'/></method></interface>";
typedef struct {
    DBusMessageIter criteria[4]; /* states, attributes, roles, interfaces */
    dbus_int32_t match[4];dbus_bool_t invert;
} ax_collection_rule;
static bool ax_collection_read_rule(DBusMessageIter *iter,ax_collection_rule *rule) {
    DBusMessageIter fields;dbus_message_iter_recurse(iter,&fields);
    for(unsigned i=0;i<4;i++) {
        dbus_message_iter_recurse(&fields,&rule->criteria[i]);
        dbus_message_iter_next(&fields);dbus_message_iter_get_basic(&fields,&rule->match[i]);
        if(rule->match[i]<1 || rule->match[i]>4)return false;
        dbus_message_iter_next(&fields);
    }
    dbus_message_iter_get_basic(&fields,&rule->invert);return true;
}
static bool ax_collection_combine(unsigned type,size_t count,size_t hits,bool empty) {
    if(!count)return type==4?empty:true;
    return type==2?hits!=0:type==3?hits==0:hits==count;
}
static bool ax_collection_bits(DBusMessageIter criteria,unsigned type,const unsigned *bits,size_t words) {
    size_t count=0,hits=0,word=0;bool empty=true;
    for(size_t i=0;i<words;i++)if(bits[i])empty=false;
    while(dbus_message_iter_get_arg_type(&criteria)!=DBUS_TYPE_INVALID) {
        dbus_int32_t value;dbus_message_iter_get_basic(&criteria,&value);
        unsigned requested=(unsigned)value,present=word<words?bits[word]:0;
        while(requested){unsigned bit=requested&(~requested+1u);count++;if(present&bit)hits++;requested&=requested-1u;}
        word++;dbus_message_iter_next(&criteria);
    }
    return ax_collection_combine(type,count,hits,empty);
}
static bool ax_collection_roles(const ax_collection_rule *rule,unsigned value) {
    unsigned bits[4]={0};if(value<128)bits[value/32]|=1u<<(value%32);
    return ax_collection_bits(rule->criteria[2],(unsigned)rule->match[2],bits,4);
}
static bool ax_collection_interface(ps_a11y_native *w,const ps_a11y_node *node,const char *name) {
    static const char *names[]={"Accessible","Component","Action","Value","Text","EditableText",
        "Hypertext","Hyperlink","Table","TableCell","Collection"};
    if(!strncasecmp(name,AX_PREFIX,strlen(AX_PREFIX)))name+=strlen(AX_PREFIX);
    for(size_t i=0;i<sizeof names/sizeof *names;i++)if(!strcasecmp(name,names[i])) {
        char full[80];snprintf(full,sizeof full,AX_PREFIX "%s",names[i]);
        return interface_supported(w,node,full);
    }
    return false;
}
static bool ax_collection_matches(ps_a11y_native *w,const ps_a11y_node *node,const ax_collection_rule *rule) {
    unsigned bits[2];state_bits(node,w->visible,w->active,w->visible && !w->model->suspended,bits);
    bool result=ax_collection_bits(rule->criteria[0],(unsigned)rule->match[0],bits,2);
    /* Accessible.GetAttributes currently publishes an empty dictionary on all
     * these nodes. Matching must use that same dictionary, not invent attrs. */
    DBusMessageIter attr=rule->criteria[1];size_t count=0;
    while(dbus_message_iter_get_arg_type(&attr)!=DBUS_TYPE_INVALID){count++;dbus_message_iter_next(&attr);}
    result=result && ax_collection_combine((unsigned)rule->match[1],count,0,true);
    result=result && ax_collection_roles(rule,role(w,node));
    DBusMessageIter iface=rule->criteria[3];count=0;size_t hits=0;
    while(dbus_message_iter_get_arg_type(&iface)!=DBUS_TYPE_INVALID) {
        const char *name;dbus_message_iter_get_basic(&iface,&name);count++;
        if(ax_collection_interface(w,node,name))hits++;
        dbus_message_iter_next(&iface);
    }
    result=result && ax_collection_combine((unsigned)rule->match[3],count,hits,false);
    return rule->invert?!result:result;
}
typedef struct {
    ax_reply *reply;DBusMessageIter *array;const ax_collection_rule *rule;
    size_t remaining;bool limited,reverse,traverse;
} ax_collection_query;
static void ax_collection_walk(ps_a11y_native *w,const ps_a11y_node *parent,ax_collection_query *query,unsigned depth) {
    /* Document -> table -> cell -> link is the longest document path. No
     * dense rows*columns allocation or recursive model callback is needed. */
    if(depth>3){query->reply->okay=false;return;}
    size_t count=ax_child_count_locked(w,parent);
    for(size_t i=0;i<count && query->reply->okay && (!query->limited || query->remaining);i++) {
        size_t index=query->reverse?count-1-i:i;uint64_t id;ps_a11y_node child;
        if(!ax_child_id_locked(w,parent,index,&id)){query->reply->okay=false;return;}
        const ps_a11y_node *live=ps_a11y_find(w->model,id);
        if(live)child=ax_semantic_node(w,live);
        else if(!ax_table_snapshot(w,id,&child)){query->reply->okay=false;return;}
        bool descend=query->traverse;
        /* A table-only role rule cannot match cells/headers/links. Prune this
         * common Orca query without enumerating a sparse table's virtual grid. */
        if(child.role==AX_TABLE_ROLE && !query->rule->invert &&
           !ax_collection_roles(query->rule,56) && !ax_collection_roles(query->rule,57) &&
           !ax_collection_roles(query->rule,88))descend=false;
        if(query->reverse && descend)ax_collection_walk(w,&child,query,depth+1);
        if(!query->reply->okay || (query->limited && !query->remaining))break;
        if(ax_collection_matches(w,&child,query->rule)) {
            local_reference(query->reply,query->array,w->server,w->window_id,id);
            if(query->limited)query->remaining--;
        }
        if(!query->reverse && descend && (!query->limited || query->remaining))ax_collection_walk(w,&child,query,depth+1);
    }
}
static const char *ax_collection_method(ps_a11y_native *w,const ps_a11y_node *node,DBusMessage *message,const char *method,ax_reply *reply) {
    if(strcmp(method,"GetMatches"))return DBUS_ERROR_NOT_SUPPORTED;
    if(!dbus_message_has_signature(message,"(aiia{ss}iaiiasib)uib"))return DBUS_ERROR_INVALID_ARGS;
    DBusMessageIter args;dbus_message_iter_init(message,&args);ax_collection_rule rule;
    if(!ax_collection_read_rule(&args,&rule))return DBUS_ERROR_INVALID_ARGS;
    dbus_uint32_t order;dbus_int32_t count;dbus_bool_t traverse;
    dbus_message_iter_next(&args);dbus_message_iter_get_basic(&args,&order);
    dbus_message_iter_next(&args);dbus_message_iter_get_basic(&args,&count);
    dbus_message_iter_next(&args);dbus_message_iter_get_basic(&args,&traverse);
    if(count<0 || !order || order>6)return DBUS_ERROR_INVALID_ARGS;
    if(order!=1 && order!=4)return DBUS_ERROR_NOT_SUPPORTED;
    SDL_LockMutex(w->mutex);
    DBusMessageIter array;open_container(reply,&reply->root,DBUS_TYPE_ARRAY,"(so)",&array);
    ax_collection_query query={reply,&array,&rule,(size_t)count,count!=0,order==4,traverse!=0};
    ax_collection_walk(w,node,&query,0);
    close_container(reply,&reply->root,&array);SDL_UnlockMutex(w->mutex);return NULL;
}
