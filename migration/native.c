// ABI glue for PCRE2, SQLite and the Blender adapter.
// Handles are checked slot numbers. No addresses cross the script boundary.
#define PCRE2_CODE_UNIT_WIDTH 8
#include <pcre2.h>
#include <json-c/json.h>
#include <sqlite3.h>
#include <stdint.h>
#include <limits.h>
#include <string.h>
#define FRAME_LIMIT (8 * 1024 * 1024)
#define DATA_LIMIT (64 * 1024 * 1024)
static int plain_string(json_object *v) {
    return json_object_is_type(v,json_type_string) &&
        strlen(json_object_get_string(v))==(size_t)json_object_get_string_len(v);
}
#include <stdio.h>
#include <stdlib.h>
typedef json_object J;
#define at(a,i) json_object_array_get_idx(a,i)
#define size(a) json_object_array_length(a)
#define str(a) json_object_get_string(a)
#define num(a) json_object_get_int64(a)
#define add(a,v) json_object_array_add(a,v)
#define eq(a,b) (!strcmp(a,b))
static _Thread_local char *response;
static _Thread_local char failure[512];
static J *bad(const char *s) {
    snprintf(failure,sizeof failure,"%s",s?s:"native error");
    return NULL;
}
static J *capture(const char *s, PCRE2_SIZE *p, int i) {
    return p[i*2]==PCRE2_UNSET ? NULL :
        json_object_new_string_len(s+p[i*2],p[i*2+1]-p[i*2]);
}
static void append_result(struct printbuf *buf,const char *text,size_t n) {
    if(!buf||n>DATA_LIMIT-(size_t)buf->bpos||printbuf_memappend(buf,text,(int)n)<0)
        bad("regular expression output limit");
}
static J *regex_call(const char *op,J *args) {
    int sub=eq(op,"sub")||eq(op,"subn"), compile=eq(op,"compile"), all=eq(op,"findall");
    if(!compile&&!sub&&!all&&!eq(op,"search")&&!eq(op,"match")&&!eq(op,"fullmatch"))
        return bad("unsupported regular expression operation");
    if(sub&&!plain_string(at(args,1)))return bad("invalid replacement");
    size_t fi=compile?1:sub?4:2;
    int flags=size(args)>fi?num(at(args,fi)):0;
    int err;
    PCRE2_SIZE off;
    const char *pattern=str(at(args,0));
    if (!pattern || !json_object_is_type(at(args,0),json_type_string) || flags & ~122) return bad("invalid pattern or flags");
    pcre2_code *code=pcre2_compile((PCRE2_SPTR)pattern,json_object_get_string_len(at(args,0)),
        PCRE2_UTF|PCRE2_UCP|(flags&2?PCRE2_CASELESS:0)|(flags&8?PCRE2_MULTILINE:0)|
        (flags&16?PCRE2_DOTALL:0)|(flags&64?PCRE2_EXTENDED:0),&err,&off,NULL);
    if(!code) return bad("invalid regular expression");
    if(compile){pcre2_code_free(code);return json_object_get(args);}
    const char *s=str(at(args,1+sub));
    size_t n=json_object_get_string_len(at(args,1+sub));
    if(!json_object_is_type(at(args,1+sub),json_type_string)){pcre2_code_free(code);return bad("expected string");}
    pcre2_match_data *data=pcre2_match_data_create_from_pattern(code,NULL);
    pcre2_match_context *ctx=pcre2_match_context_create(NULL);
    if(!ctx||!data){
        pcre2_match_data_free(data);pcre2_match_context_free(ctx);pcre2_code_free(code);
        return bad("cannot allocate match context");
    }
    pcre2_set_match_limit(ctx,1000000);
    pcre2_set_depth_limit(ctx,1000);
    pcre2_set_heap_limit(ctx,32768);
    uint32_t count=pcre2_get_ovector_count(data);
    uint32_t mode=eq(op,"match")?PCRE2_ANCHORED:eq(op,"fullmatch")?PCRE2_ANCHORED|PCRE2_ENDANCHORED:0;
    struct printbuf *buf=sub?printbuf_new():NULL;
    J *out=all?json_object_new_array():NULL;
    size_t pos=0,last=0;
    int limit=sub&&size(args)>3?num(at(args,3)):0, hits=0;
    if((sub&&!buf)||(all&&!out))bad("allocation failed");
    size_t budget=DATA_LIMIT;
    while(!*failure && pos<=n && (!sub||!limit||hits<limit)){
        int rc=pcre2_match(code,(PCRE2_SPTR)s,n,pos,mode,data,NULL);
        if(rc==PCRE2_ERROR_NOMATCH) break;
        if(rc<0){bad("regular expression match failed");break;}
        PCRE2_SIZE *p=pcre2_get_ovector_pointer(data);
        if(p[0]<pos||p[1]<p[0]||p[1]>n||hits>=100000){bad("invalid or excessive matches");break;}
        for(unsigned i=0;!sub&&i<count;i++){
            size_t bytes=64+(p[2*i]==PCRE2_UNSET?0:p[2*i+1]-p[2*i]);
            if(bytes>budget){bad("match result limit");break;}
            budget-=bytes;
        }
        if(*failure)break;
        if(sub){
            append_result(buf,s+last,p[0]-last);
            const char *r=str(at(args,1));
            if(!json_object_is_type(at(args,1),json_type_string)){bad("expected replacement string");break;}
            for(;!*failure&&*r;r++){
                if(*r!='\\'){append_result(buf,r,1);continue;}
                r++;
                if(*r>='1'&&*r<='9'){
                    unsigned i=*r-'0';
                    if(i>=count){bad("invalid group reference");break;}
                    if(p[i*2]!=PCRE2_UNSET) append_result(buf,s+p[i*2],p[i*2+1]-p[i*2]);
                }else if(*r=='n'||*r=='t'||*r=='\\') append_result(buf,*r=='n'?"\n":*r=='t'?"\t":"\\",1);
                else {bad("unsupported replacement escape");break;}
            }
            last=p[1];
        } else if(all && count<=2){
            J *value=capture(s,p,count-1);
            add(out,value?value:json_object_new_string(""));
        } else {
            J *groups=json_object_new_array();
            for(unsigned i=all;i<count;i++){
                J *v=capture(s,p,i);
                add(groups,all&&!v?json_object_new_string(""):v);
            }
            if(all) add(out,groups);
            else {out=groups;break;}
        }
        hits++;
        pos=p[1];
        if(p[0]==p[1]){
            pos++;
            while(pos<n&&(s[pos]&0xc0)==0x80)pos++;
        }
    }
    if(sub&&!*failure)append_result(buf,s+last,n-last);
    if(buf){out=json_object_new_string_len(buf->buf,buf->bpos);printbuf_free(buf);}
    if(eq(op,"subn")){
        J *pair=json_object_new_array();
        add(pair,out);add(pair,json_object_new_int(hits));out=pair;
    }
    pcre2_match_context_free(ctx);
    pcre2_match_data_free(data);
    pcre2_code_free(code);
    return out;
}

static _Thread_local sqlite3 *dbs[128];
static J *query(sqlite3 *db,const char *sql,J *params){
    sqlite3_stmt *stmt=NULL;
    const char *tail=NULL;
    if(!sql||sqlite3_prepare_v2(db,sql,-1,&stmt,&tail)!=SQLITE_OK)return bad(sqlite3_errmsg(db));
    if(!stmt)return bad("empty statement");
    if(tail[strspn(tail," \n\t\r")] || (params&&!json_object_is_type(params,json_type_array)) ||
        sqlite3_bind_parameter_count(stmt)!=(params?(int)size(params):0)){
        sqlite3_finalize(stmt);return bad("expected one statement and matching positional parameters");
    }
    for(int i=1;i<=sqlite3_bind_parameter_count(stmt);i++){
        J *v=at(params,i-1);
        int bound;
        switch(json_object_get_type(v)){
        case json_type_null:bound=sqlite3_bind_null(stmt,i);break;
        case json_type_boolean:case json_type_int:bound=sqlite3_bind_int64(stmt,i,num(v));break;
        case json_type_double:bound=sqlite3_bind_double(stmt,i,json_object_get_double(v));break;
        case json_type_string:bound=sqlite3_bind_text(stmt,i,str(v),json_object_get_string_len(v),SQLITE_TRANSIENT);break;
        default:sqlite3_finalize(stmt);return bad("unsupported parameter");
        }
        if(bound!=SQLITE_OK){sqlite3_finalize(stmt);return bad(sqlite3_errmsg(db));}
    }
    const char *word=sql+strspn(sql," \n\r\t");
    if(sqlite3_get_autocommit(db)&&(!sqlite3_strnicmp(word,"insert",6)||!sqlite3_strnicmp(word,"update",6)||
        !sqlite3_strnicmp(word,"delete",6)||!sqlite3_strnicmp(word,"replace",7))){
        if(sqlite3_exec(db,"BEGIN",NULL,NULL,NULL)!=SQLITE_OK){sqlite3_finalize(stmt);return bad(sqlite3_errmsg(db));}
    }
    J *rows=json_object_new_array();
    int rc;
    size_t budget=DATA_LIMIT;
    while((rc=sqlite3_step(stmt))==SQLITE_ROW){
        size_t cost=64*(1+(size_t)sqlite3_column_count(stmt));
        if(cost>budget){bad("database result limit");break;}
        budget-=cost;
        J *row=json_object_new_array();
        add(rows,row);
        for(int i=0;i<sqlite3_column_count(stmt);i++){
            switch(sqlite3_column_type(stmt,i)){
            case SQLITE_INTEGER:add(row,json_object_new_int64(sqlite3_column_int64(stmt,i)));break;
            case SQLITE_FLOAT:add(row,json_object_new_double(sqlite3_column_double(stmt,i)));break;
            case SQLITE_NULL:add(row,NULL);break;
            case SQLITE_TEXT:{
                const unsigned char *text=sqlite3_column_text(stmt,i);
                size_t bytes=sqlite3_column_bytes(stmt,i);
                if(!text||bytes>budget){bad("database text limit");break;}
                budget-=bytes;
                add(row,json_object_new_string_len((const char*)text,bytes));break;
            }
            default:bad("blob results unsupported");break;
            }
            if(*failure)break;
        }
        if(*failure)break;
    }
    if(!*failure&&rc!=SQLITE_DONE)bad(sqlite3_errmsg(db));
    sqlite3_finalize(stmt);
    return rows;
}
static _Thread_local int64_t generation[128];
static J *sql_call(const char *op,J *args){
    if(eq(op,"connect")){
        const char *path=str(at(args,0));
        if(size(args)!=1||!plain_string(at(args,0)))return bad("invalid database path");
        for(int i=1;i<128;i++) if(!dbs[i]){
            if(sqlite3_open(path,&dbs[i])==SQLITE_OK){
                sqlite3_busy_timeout(dbs[i],5000);
                sqlite3_limit(dbs[i],SQLITE_LIMIT_LENGTH,DATA_LIMIT);
#ifdef SQLITE_DBCONFIG_DEFENSIVE
                sqlite3_db_config(dbs[i],SQLITE_DBCONFIG_DEFENSIVE,1,NULL);
#endif
#ifdef SQLITE_DBCONFIG_TRUSTED_SCHEMA
                sqlite3_db_config(dbs[i],SQLITE_DBCONFIG_TRUSTED_SCHEMA,0,NULL);
#endif
                return json_object_new_int64(++generation[i]*128+i);
            }
            sqlite3_close(dbs[i]);dbs[i]=NULL;return bad("cannot open database");
        }
        return bad("too many connections");
    }
    int64_t token=num(at(args,0)),id=token%128;
    if(id<=0||generation[id]!=token/128||!dbs[id])return bad("closed connection");
    sqlite3 *db=dbs[id];
    if(eq(op,"close")){sqlite3_close(db);dbs[id]=NULL;return NULL;}
    if(eq(op,"commit")||eq(op,"rollback")){
        if(!sqlite3_get_autocommit(db)&&sqlite3_exec(db,op,NULL,NULL,NULL)!=SQLITE_OK)return bad(sqlite3_errmsg(db));
        return NULL;
    }
    if(!eq(op,"execute")||size(args)<2||size(args)>3||!plain_string(at(args,1)))
        return bad("invalid database command");
    return query(db,str(at(args,1)),size(args)>2?at(args,2):NULL);
}
#include <unistd.h>
static J *blender(const char *op,J *args){
    const char *fd=getenv("PYBLOOD_BLENDER_FD");
    if(!fd)return bad("use run-bpy to launch this binary");
    char *end;
    long number=strtol(fd,&end,10);
    if(*end||number<3||number>INT_MAX||strpbrk(op," \r\n"))return bad("invalid Blender channel");
    const char *body=json_object_to_json_string_ext(args,JSON_C_TO_STRING_PLAIN);
    if(!body||strlen(op)+strlen(body)+2>FRAME_LIMIT)return bad("invalid Blender request size");
    int handle=dup((int)number);
    if(handle<0)return bad("Blender channel closed");
    FILE *stream=fdopen(handle,"r+");
    if(!stream){close(handle);return bad("cannot access Blender channel");}
    char *line=malloc(FRAME_LIMIT+1);
    J *value=NULL;
    if(!line||fprintf(stream,"%s %s\n",op,body)<0||fflush(stream)||
       !fgets(line,FRAME_LIMIT+1,stream)||!strchr(line,'\n'))bad("invalid Blender response");
    else if(line[0]=='!')bad(line+1);
    else value=json_tokener_parse(line);
    fclose(stream);
    free(line);
    return value;
}
static J *tempdir(void){
    char path[]="/tmp/pyblood.XXXXXXXX";
    return mkdtemp(path)?json_object_new_string(path):bad("cannot create temporary directory");
}
int64_t pyb_request(const char *buf,size_t len){
    failure[0]=0;
    free(response);response=NULL;
    if(!buf||!len||len>DATA_LIMIT||memchr(buf,0,len))return 0;
    char *copy=strndup(buf,len);
    if(!copy)return 0;
    J *msg=json_tokener_parse(copy);
    free(copy);
    if(!msg||!json_object_is_type(msg,json_type_array)||size(msg)!=2||
        !json_object_is_type(at(msg,1),json_type_array)||!plain_string(at(msg,0))){
        json_object_put(msg);return 0;
    }
    const char *op=str(at(msg,0));
    J *args=at(msg,1);
    J *result=eq(op,"tempfile.TemporaryDirectory")?tempdir():!strncmp(op,"re.",3)?regex_call(op+3,args):
        !strncmp(op,"bpy.",4)?blender(op+4,args):
        !strncmp(op,"sqlite3.",8)?sql_call(op+8,args):bad("unknown native service");
    const char *text=*failure?failure:json_object_to_json_string_ext(result,JSON_C_TO_STRING_PLAIN);
    if(text&&strlen(text)<=DATA_LIMIT)response=strdup(text);
    json_object_put(result);json_object_put(msg);
    if(!response)return 0;
    int64_t n=strlen(response);
    return *failure?-n:n;
}
void pyb_receive(char *buf,size_t len){
    if(response&&strlen(response)==len)memcpy(buf,response,len);
    free(response);response=NULL;
}
