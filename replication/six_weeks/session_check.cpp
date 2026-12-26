// Standalone check for full Nasdaq sessions. Read CSV, never a book.
// Do not share the 100ms counts. Only aggregate diagnostics go into the report.
#include <array>
#include <charconv>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>
using namespace std;
long num(string_view s) {
    long val=0;
    auto p=from_chars(s.data(),s.data()+s.size(),val);
    if(p.ec!=errc{} || p.ptr!=s.data()+s.size()) throw runtime_error("unexpected number");
    return val;
}
int main(int argc,char** argv){
    ios::sync_with_stdio(false); cin.tie(nullptr);
    if(argc!=4) return 1;
    const auto start=num(argv[3]);
    if(start!=48600 && start!=52200)return 1;
    vector<array<long,2>> bins(234000);
    string line;
    getline(cin,line);
    if(line!="ts_recv,ts_event,rtype,publisher_id,instrument_id,action,side,price,size,channel_id,order_id,flags,ts_in_delta,sequence,symbol")return 2;
    long rows=0, total=0, flagged=0, in_window=0, flagged_scored=0;
    while(getline(cin,line)){
        ++rows;
        // Only inspect fill rows. In the controlled CSV, action is the only possible F field.
        if(line.find(",F,")==string::npos)continue;
        array<string_view,15> f;string_view x(line);
        for(int i=0;i<14;i++){
            auto cut=x.find(',');
            if(cut==x.npos)return 3;
            f[i]=x.substr(0,cut);x.remove_prefix(cut+1);
        }
        f[14]=x;
        if(f[5]!="F" || f[14]!=argv[1] || f[0].substr(0,10)!=argv[2] || f[0].size()!=30 ||
           (f[6]!="B"&&f[6]!="A")||num(f[8])<=0||num(f[10])<=0)return 4;
        ++total;
        bool flag=(num(f[11])&8)!=0;
        flagged+=flag;
        // Input start is the NY 09:30 open in seconds after UTC midnight.
        auto s=f[0];
        long i=36000*num(s.substr(11,2))+600*num(s.substr(14,2))-10*start+10*num(s.substr(17,2))+num(s.substr(20,1));
        if(i>=0&&i<234000){
            ++bins.at(i).at(f[6]=="A");
            if(i>=1200){in_window++;flagged_scored+=flag;}
        }
    }
    if(!cin.eof() || !total)return 5;
    cout<<rows<<' '<<total<<' '<<flagged<<' '<<in_window<<' '<<flagged_scored<<'\n';
    for(auto p:bins)cout<<p[0]<<' '<<p[1]<<'\n';
}
