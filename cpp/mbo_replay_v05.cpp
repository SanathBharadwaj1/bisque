// XNAS.ITCH MBO single-symbol replay with completed-event snapshots.
// Feed format: Databento pretty-price, pretty-UTC CSV. Input stdin.
#include <algorithm>
#include <array>
#include <charconv>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>
using i64=std::int64_t; using u64=std::uint64_t;
constexpr i64 NS=1000000000LL, MS=1000000LL, STEP=500*MS, TTL=250*MS;
i64 OPEN=52200*NS, CLOSE=75600*NS, START=OPEN+300*NS, END=CLOSE-300*NS;
constexpr int NB=234000;
i64 number(std::string_view s){i64 x=0;auto [p,e]=std::from_chars(s.data(),s.data()+s.size(),x);if(e!=std::errc()||p!=s.data()+s.size())throw std::runtime_error("bad integer");return x;}
u64 unum(std::string_view s){u64 x=0;auto [p,e]=std::from_chars(s.data(),s.data()+s.size(),x);if(e!=std::errc()||p!=s.data()+s.size())throw std::runtime_error("bad unsigned integer");return x;}
i64 time_ns(std::string_view s){if(s.size()!=30||s[10]!='T'||s[19]!='.'||s.back()!='Z')throw std::runtime_error("timestamp must be pretty UTC nanoseconds");return (number(s.substr(11,2))*3600+number(s.substr(14,2))*60+number(s.substr(17,2)))*NS+number(s.substr(20,9));}
i64 price_ns(std::string_view s){auto d=s.find('.');if(s.empty()||d==s.npos||s.size()-d-1>9)throw std::runtime_error("price must be decimal");i64 frac=number(s.substr(d+1));for(size_t k=s.size()-d-1;k<9;k++)frac*=10;return number(s.substr(0,d))*NS+frac;}
struct Order{i64 px,qty;int side;u64 serial;};
struct Top{i64 bid=0,ask=0,bq=0,aq=0; bool valid()const{return bid>0&&ask>bid&&bq>0&&aq>0;}};
struct Book{
 std::unordered_map<u64,Order> orders;
 std::map<i64,i64> bids,asks;u64 serial=0;
 std::map<i64,i64>& levels(int s){return s==1?bids:asks;}
 const std::map<i64,i64>& levels(int s)const{return s==1?bids:asks;}
 void clear(){orders.clear();bids.clear();asks.clear();}
 void delta(int side,i64 px,i64 n){auto& lv=levels(side);auto it=lv.find(px);
   if(it==lv.end()){if(n<=0)throw std::runtime_error("decrement missing level");lv.emplace(px,n);}
   else{it->second+=n;if(it->second<0)throw std::runtime_error("negative level");if(!it->second)lv.erase(it);}}
 void add(u64 id,int s,i64 px,i64 qty){if(!id||!s||px<=0||qty<=0||orders.contains(id))throw std::runtime_error("invalid/duplicate add");orders.emplace(id,Order{px,qty,s,++serial});delta(s,px,qty);}
 Order get(u64 id)const{auto it=orders.find(id);if(it==orders.end())throw std::runtime_error("unknown order "+std::to_string(id));return it->second;}
 void cancel(u64 id,i64 qty){auto it=orders.find(id);if(it==orders.end()||qty<=0||qty>it->second.qty)throw std::runtime_error("invalid cancel"); auto o=it->second;delta(o.side,o.px,-qty);it->second.qty-=qty;if(!it->second.qty)orders.erase(it);}
 Top top()const{Top t;if(!bids.empty()){t.bid=bids.rbegin()->first;t.bq=bids.rbegin()->second;}if(!asks.empty()){t.ask=asks.begin()->first;t.aq=asks.begin()->second;}return t;}
 i64 volume(int s,i64 px)const{auto& lv=levels(s);auto it=lv.find(px);return it==lv.end()?0:it->second;}
 void audit()const{std::map<i64,i64> b,a;for(auto& [id,o]:orders){if(o.qty<=0)throw std::runtime_error("invalid resting quantity");(o.side==1?b:a)[o.px]+=o.qty;}if(b!=bids||a!=asks)throw std::runtime_error("level reconciliation failed");}
};
// 0 no valid decision, 1 waiting, 2 active, 3 shadow fill, 4 expiry,
// 5 stale activation, 6 price disappeared, 7 crossed/invalid, 8 priority mismatch.
struct Quote{int side=0,lag=0,status=0;i64 px=0,ahead=0,activation=0,expiry=0;u64 cut=0;};
struct Decision{bool made=false;Top t; i64 clock=0;std::array<Quote,6> q;};
struct Replay{
 Book b;Decision d;std::ofstream grid;std::vector<std::array<int,7>> counts=std::vector<std::array<int,7>>(NB);
 i64 next=START,prev=-1,lasttime=-1;u64 rows=0,groups=0,audits=0,clamped=0,badclock=0,regbad=0,regcross=0,regclears=0,
  adds=0,cancels=0,execs=0,others=0,regular_events=0,priority_mismatch=0,initial_clear=0,ignored=0;
 i64 first=-1,last=-1;bool initialized=false;int group_trades=0;u64 pending_id=0; i64 pending_qty=0;u64 groupseq=0; i64 grouptime=-1;bool ingroup=false;
 std::string symbol,date;
 Replay(const std::string& pref):grid(pref+".grid.csv"){if(!grid)throw std::runtime_error("failed grid open");grid<<"clock_ns,bid,ask,bq,aq,next_bid,next_ask,next_bq,next_aq";
 for(int l:{0,5,25})for(char s:{'b','a'})grid<<",s"<<l<<s;grid<<"\n";}
 void mark(i64 t,int k){if(t>=OPEN&&t<CLOSE){counts[(t-OPEN)/(100*MS)][k]++;regular_events++;}}
 void emit(Top now){if(!d.made)return;grid<<d.clock<<','<<d.t.bid<<','<<d.t.ask<<','<<d.t.bq<<','<<d.t.aq<<','<<now.bid<<','<<now.ask<<','<<now.bq<<','<<now.aq;for(auto& q:d.q)grid<<','<<q.status;grid<<"\n";}
 void start(i64 t){d=Decision{};d.made=true;d.clock=t;d.t=b.top();int j=0;for(int lag:{0,5,25})for(int side:{1,-1}){
 auto& q=d.q[j++];q.side=side;q.lag=lag;q.px=side==1?d.t.bid:d.t.ask;q.activation=t+lag*MS;q.expiry=q.activation+TTL+lag*MS;q.status=d.t.valid()?1:0;}}
 void activate(Quote& q){Top t=b.top();if(!t.valid()||q.px!=(q.side==1?t.bid:t.ask)){q.status=5;return;}
 q.ahead=b.volume(q.side,q.px);q.cut=b.serial;q.status=q.ahead>0?2:5;}
 void advance(i64 t){ // time boundary before same-timestamp exchange group
   while(true){i64 k=next<=END?next:std::numeric_limits<i64>::max();for(auto& q:d.q){if(q.status==1)k=std::min(k,q.activation);if(q.status==2)k=std::min(k,q.expiry);}
    if(k>t)break;
    if(k==next&&next<=END){emit(b.top());if(k<END)start(k);else d=Decision{};next+=STEP;}
    for(auto& q:d.q){if(q.status==1&&q.activation==k)activate(q);if(q.status==2&&q.expiry==k)q.status=4;}
   }}
 void removal(const Order& o,i64 qty,bool execution){for(auto& q:d.q)if(q.status==2&&q.side==o.side&&q.px==o.px){
  if(o.serial<=q.cut){q.ahead-=qty;if(q.ahead<0)throw std::runtime_error("shadow ahead became negative");}
  else if(execution){if(q.ahead==0)q.status=3;else{q.status=8;priority_mismatch++;}}
 }}
 void after_group(i64 t){auto top=b.top();if(t>=OPEN&&t<CLOSE&&!top.valid())regcross++;
 for(auto& q:d.q)if(q.status==2){if(!top.valid()||(q.side==1&&top.ask<=q.px)||(q.side==-1&&top.bid>=q.px))q.status=7;else if(!b.volume(q.side,q.px))q.status=6;}
 }
 void record(const std::array<std::string_view,15>& a){
  i64 t=time_ns(a[0]);if(date.empty())date=std::string(a[0].substr(0,10));else if(a[0].substr(0,10)!=date)throw std::runtime_error("mixed UTC dates");
  if(symbol.empty())symbol=std::string(a[14]);else if(a[14]!=symbol)throw std::runtime_error("mixed symbol");
  if(a[2]!="160"||a[3]!="2")throw std::runtime_error("unexpected schema/publisher");
  int flags=int(number(a[11]));if(flags&(64|16))throw std::runtime_error("not MBO");
  if(flags&8)badclock++;if(flags&4){if(t>=OPEN&&t<CLOSE)regbad++;throw std::runtime_error("unrecoverable book gap");}
  if(t<prev){clamped++;if(prev-t>5*MS&&t>=OPEN&&t<CLOSE)throw std::runtime_error("receive-clock regression >5ms");t=prev;}
  prev=t; if(first<0)first=t;last=t;rows++;
  u64 seq=unum(a[13]);char ac=a[5].empty()?'?':a[5][0];
  int side=a[6]=="B"?1:a[6]=="A"?-1:0;i64 qty=number(a[8]);u64 id=unum(a[10]);
  if(!ingroup){advance(t);groupseq=seq;grouptime=t;ingroup=true;}
  else {if(t!=grouptime)throw std::runtime_error("receive timestamp changed before F_LAST");if(seq!=groupseq){if(pending_id)throw std::runtime_error("sequence changed during fill/cancel");for(int i=0;i<group_trades;i++){others++;mark(grouptime,6);}group_trades=0;groupseq=seq;}}
  if(!initialized&&ac!='R')throw std::runtime_error("no initial book clear");
  if(ac=='R'){if(initialized&&t>=OPEN&&t<CLOSE){regclears++;throw std::runtime_error("regular session book reset");}initialized=true;initial_clear++;b.clear();pending_id=0;group_trades=0;for(auto& q:d.q)if(q.status==2)q.status=7;}
  else if(ac=='A'){b.add(id,side,price_ns(a[7]),qty);adds++;mark(t,side==1?0:1);}
  else if(ac=='F'){if(!id||pending_id||qty<=0)throw std::runtime_error("invalid fill");auto o=b.get(id);if(o.side!=side||qty>o.qty)throw std::runtime_error("fill mismatch");pending_id=id;pending_qty=qty;}
  else if(ac=='C'){auto o=b.get(id);if(side!=o.side||qty>o.qty||qty<=0)throw std::runtime_error("cancel mismatch");if(price_ns(a[7])!=o.px)throw std::runtime_error("cancel price mismatch");
   bool ex=pending_id!=0;if(ex&&(id!=pending_id||qty!=pending_qty))throw std::runtime_error("fill/cancel mismatch");
   removal(o,qty,ex);b.cancel(id,qty);if(ex){execs++;mark(t,o.side==1?4:5);pending_id=0;group_trades=0;}else{cancels++;mark(t,o.side==1?2:3);}}
  else if(ac=='T')group_trades++;
  else if(ac=='N')ignored++;
  else throw std::runtime_error("unsupported action");
  // R initial records may be flagged bad timestamp without F_LAST; standalone clear is atomic.
  if((flags&128)||ac=='R'){
   if(pending_id)throw std::runtime_error("fill without decrement");
   for(int i=0;i<group_trades;i++){others++;mark(t,6);}group_trades=0;groups++;ingroup=false;after_group(t);
  }
  if(rows%500000==0&&!ingroup){b.audit();audits++;}
 }
 void finish(const std::string& pref,bool partial){
   if(ingroup)throw std::runtime_error("incomplete final event");if(!partial&&last<CLOSE)throw std::runtime_error("file ends before regular close");if(!partial)advance(END);
   b.audit();audits++; grid.close();
   std::ofstream c(pref+".counts.csv");c<<"bin,add_bid,add_ask,cancel_bid,cancel_ask,execute_bid,execute_ask,other\n";
   for(int i=0;i<NB;i++){auto& v=counts[i];if(std::any_of(v.begin(),v.end(),[](int x){return x>0;})){c<<i;for(auto x:v)c<<','<<x;c<<"\n";}}
   std::ofstream o(pref+".diag.json");o<<"{\n \"symbol\": \""<<symbol<<"\",\n \"date\": \""<<date<<"\",\n \"raw_rows\": "<<rows<<",\n \"groups\": "<<groups<<",\n \"adds\": "<<adds<<",\n \"cancels\": "<<cancels<<",\n \"executions\": "<<execs<<",\n \"other\": "<<others<<",\n \"ignored_N\": "<<ignored<<",\n \"regular_events\": "<<regular_events<<",\n \"bad_clock_flags\": "<<badclock<<",\n \"clamped_receive_timestamps\": "<<clamped<<",\n \"regular_invalid_or_crossed_groups\": "<<regcross<<",\n \"book_clears\": "<<initial_clear<<",\n \"level_audits\": "<<audits<<",\n \"priority_mismatch\": "<<priority_mismatch<<",\n \"first_clock_ns\": "<<first<<",\n \"last_clock_ns\": "<<last<<",\n \"final_live_orders\": "<<b.orders.size()<<"\n}\n";
 }
};
int main(int argc,char** argv){
 if(argc<3){std::cerr<<"usage: mbo_replay_v05 output_prefix open_utc_seconds [--partial]\n";return 1;}
 try{auto open=number(argv[2]);if(open!=52200&&open!=48600)throw std::runtime_error("unsupported UTC session open");OPEN=open*NS;CLOSE=OPEN+23400*NS;START=OPEN+300*NS;END=CLOSE-300*NS;}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
 Replay r(argv[1]);std::string line;std::getline(std::cin,line);
 if(!line.empty()&&line.back()=='\r')line.pop_back();
 if(line!="ts_recv,ts_event,rtype,publisher_id,instrument_id,action,side,price,size,channel_id,order_id,flags,ts_in_delta,sequence,symbol"){std::cerr<<"unexpected CSV header\n";return 1;}
 try{while(std::getline(std::cin,line)){if(!line.empty()&&line.back()=='\r')line.pop_back();std::array<std::string_view,15>a;std::string_view v(line);size_t start=0;
   for(int i=0;i<15;i++){auto end=v.find(',',start);if(i<14&&end==v.npos)throw std::runtime_error("short row");if(i==14&&end!=v.npos)throw std::runtime_error("long row");a[i]=v.substr(start,end==v.npos?v.size()-start:end-start);start=end+1;}
   r.record(a);
  }r.finish(argv[1],argc>3&&std::string(argv[3])=="--partial");
 }catch(const std::exception& e){std::cerr<<"row "<<r.rows<<": "<<e.what()<<"\n"<<line<<"\n";return 2;}
 return 0;
}
