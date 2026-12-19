"""Typeset the v0.7 paper from project root. Narrative and tables are specific to this revision."""
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from matplotlib.font_manager import findfont
from pathlib import Path
import json
base=Path("results")
a=json.loads((base/"v07/matched.json").read_text())
r=json.loads((base/"v07/summary.json").read_text())
s=Path('reproduced/paper')
s.mkdir(parents=True,exist_ok=True)
F="paper/fonts/"
for key,rel in [('tx','lato/Lato_400Regular'),('bd','lato/Lato_700Bold'),('roman','lora/Lora_400Regular'),('title','lora/Lora_700Bold'),('mono','dm-mono/DMMono_400Regular')]:
    fm.registerFont(TTFont(key,F+rel+'.ttf'))
fm.registerFont(TTFont('math',findfont('DejaVu Sans')))
fm.registerFontFamily("tx",normal="tx",bold="bd",italic="tx",boldItalic="bd")
ink='#132D3A';body='#233E4C';grey='#496673';pale='#CBD9DC';light='#F2F6F5';teal='#006D64';mint='#E2F3ED';g='#AD511E';apricot='#FBEDE2';orange='#D47238';gold='#FCB67C';white='#FFFFFF';slate='#597A89'
W,H=612,792
L=46;R=566;A=520
file=s/'Bisque-Thesis.pdf'
def start(fname,title):
    global c
    c=canvas.Canvas(str(fname),pagesize=(W,H),pageCompression=1,invariant=1)
    c.setTitle(title);c.setAuthor("Sanath Bharadwaj");c.setSubject("Nasdaq market microstructure | Bisque v0.7")
def text(x,y,msg,size=11,font='tx',color=ink,side='left',maxw=None):
    msg=str(msg);w=fm.stringWidth(msg,font,size)
    if maxw and w>maxw+1:print("WIDE",page,y,round(w,2),maxw,msg[:45])
    if side=='right':x-=w
    if side=='center':x-=w/2
    if x<23 or x+w>589:print('EDGE',page,y,msg)
    c.setFont(font,size);c.setFillColor(HexColor(color));c.drawString(x,H-y,msg)
def rect(x,y,w,h,fill):
    c.setFillColor(HexColor(fill));c.rect(x,H-y-h,w,h,fill=1,stroke=0)
def line(x,y,x2,y2,col=pale,lw=.65):
    c.setLineWidth(lw);c.setStrokeColor(HexColor(col));c.line(x,H-y,x2,H-y2)
def dot(x,y,r,col):
    c.setFillColor(HexColor(col));c.circle(x,H-y,r,fill=1,stroke=0)
def par(y,msg,x=L,w=A,size=11.15,lh=15.65,col=body,font='tx',limit=None):
    msg=msg.replace("τ",'<font name="math">τ</font>').replace("λ",'<font name="math">λ</font>')
    para=Paragraph(msg,ParagraphStyle("X",fontName=font,fontSize=size,leading=lh,textColor=HexColor(col),spaceAfter=0,splitLongWords=0))
    aw,h=para.wrap(w,800)
    para.drawOn(c,x,H-y-h)
    if y+h>(limit or 738)+.01:print("PAR",page,y,"end",round(y+h,1),"exceeds",limit or 738,msg[:31])
    return y+h
def head(i,section):
    global page
    page=i
    c.bookmarkPage('p'+str(i));c.addOutlineEntry(section,'p'+str(i),level=0,closed=False)
    rect(0,0,W,4,teal)
    for j,v in enumerate([6,12,18,9,5,14,8]):rect(L+j*3.35,43-v,2.25,v,teal if j!=2 else orange)
    text(L+31,43,'BISQUE',15.8,'bd')
    text(L+109,42,'/   RESEARCH   07',9.1,'mono',grey)
    text(R,42,section.upper(),9.1,'mono',teal,'right')
    line(L,56,R,56)
    line(L,749,R,749)
    text(L,767,'SANATH BHARADWAJ     /     DECEMBER 2026',8.25,'mono',grey)
    text(R,767,('WORKING PAPER     /     %02d   OF   07'%i),8.25,'mono',grey,'right')
def topic(i,section,ttl,sub):
    head(i,section);text(L,97,ttl,24.5,'title',ink,maxw=A)
    par(110,sub,size=11.7,lh=16.3,col=grey,limit=151)
def section(y,t):text(L,y,t,15.1,'title',ink,maxw=A)
def label(y,t,x=L,color=teal):text(x,y,t.upper(),8.9,'mono',color)
def note(y,t,limit=None):par(y,t,size=9.45,lh=13.05,col=grey,limit=limit)
def banner(y,h,name,copy,accent=teal,bg=mint):
    rect(L,y,A,h,bg);rect(L,y,3,h,accent);label(y+19,name,L+14,accent)
    par(y+27,copy,x=L+14,w=A-29,size=11.05,lh=15.55,col=ink,limit=y+h-5)
def table(y,headings,items,widths,ht=25,align=None,highlight=(),fs=10.4):
    assert sum(widths)==A
    xx=[L+sum(widths[:j]) for j in range(len(widths))]
    align=align or (['left']+['right']*(len(widths)-1))
    rect(L,y,A,23,ink)
    for j,it in enumerate(headings):
        text(xx[j]+(widths[j]-9 if align[j]=='right' else 9),y+15,it,9.35,'bd',white,align[j],widths[j]-15)
    y+=23
    for i,row in enumerate(items):
        if i in highlight:rect(L,y,A,ht,mint)
        elif i%2==1:rect(L,y,A,ht,light)
        for j,val in enumerate(row):
            text(xx[j]+(widths[j]-9 if align[j]=='right' else 9),y+ht/2+3.55,val,fs,
                 'bd' if i in highlight else 'tx',teal if i in highlight else body,align[j],widths[j]-15)
        y+=ht
    line(L,y,R,y)
    return y
def page_end():c.showPage()
def eq(y,msg):
    from matplotlib.mathtext import MathTextParser
    from matplotlib.font_manager import FontProperties
    w,h,depth,glyphs,lines=MathTextParser("path").parse('$'+msg+'$', dpi=72,prop=FontProperties(size=12.8))
    x0=(W-w)/2;y0=y+18+(h-depth*2)/2
    rect(L,y-4,A,44,light)
    for font,fs,ch,ox,oy in glyphs:
        key='form'+Path(font.fname).stem
        if key not in fm.getRegisteredFontNames():fm.registerFont(TTFont(key,font.fname))
        text(x0+ox,y0-oy,chr(ch),fs,key,ink)
    for ox,oy,rw,rh in lines:rect(x0+ox,y0-oy-rh,rw,rh,ink)
def link(x,y,msg,url):
    w=fm.stringWidth(msg,"bd",9.3)
    text(x,y,msg,9.3,'bd',teal)
    c.linkURL(url,(x,H-y-3,x+w,H-y+11),relative=0,thickness=0)
start(file,"Bisque | Forecasting bursts in Nasdaq order flow")
head(1,'Market microstructure')
text(L,107,"Forecasting bursts in",35.7,'title')
text(L,150,"Nasdaq order flow",35.7,'title')
text(L,177,'Sanath Bharadwaj',12.0,'bd',teal)
text(L+106,177,' /   McCombs School of Business, The University of Texas at Austin',10.45,'tx',grey)
text(L,196,'Independent student research   /   December 19, 2026   /   Working paper, version 0.7',10.2,'tx',grey)
line(L,212,R,212)
par(227,"A forecast can get the average right and still miss quiet periods and bursts. Does tracking the source of recent activity improve a half-second forecast more than allowing for greater variation around the average?",size=12.55,lh=18.05,font='roman',col=ink,limit=310)
label(325,'Finding   /   March 12–14, 2025')
par(336,"<b>Allowing for bursts made the larger difference.</b> With the same expected counts, switching from Poisson to a negative binomial model (NB2) reduced joint log loss by <b>52.2%</b> across Apple, Microsoft, Nvidia and QQQ. Under NB2, tracking individual sources instead of pooling them cut loss by just <b>0.019%</b>.",size=11.55,lh=16.15,limit=414)
label(434,'Joint log loss by day   /   nats per visible execution, lower is better',color=grey)
for x,clr,nm in [(L+71,slate,'Poisson'),(L+159,teal,'NB2')]:
    rect(x,449,12,7,clr);text(x+17,456,nm,9.3,'bd',body)
text(R,456,'Identical directed means in each pair',9.35,'tx',grey,'right')
for i,d in enumerate(('Mar 12','Mar 13','Mar 14')):
    y=474+i*40;text(L,y+11,d,10.8,'bd')
    for j,(k,col) in enumerate([('poisson',slate),('independent_nb',teal)]):
        v=r["cross_daily_loss"][k][i];w=v*222
        rect(L+71,y-5+j*13,w,9.6,col);text(L+77+w,y+3.4+j*13,f'{v:.3f}',9.0,'mono',col)
line(L+71,464,L+71,576)
note(593,"Each model assigns probabilities to execution counts in all half-second intervals, including empty ones. Log loss penalizes forecasts that gave little probability to what happened. The three dates cover 1,983,970 visible execution marks.",limit=628)
banner(642,83,'The limit of the claim',"The main five-day test could not clearly distinguish directed from pooled activity. The distribution result covers three dates on one venue. This study measures forecast quality and establishes no trading return.")
page_end()
topic(2,'Research design','What the model observes',"Each forecast asks how many visible executions will hit the resting bid and ask in the next half second. Four instruments give eight counts at every step.")
section(177,"From a market message to an observation")
par(188,"The C++20 reader streams Nasdaq TotalView–ITCH market-by-order records from Databento [1]. It maintains a map of order IDs and price-level depth. One exchange execution can generate a trade message, a fill annotation and a cancellation. The reader matches the fill to the corresponding decrement and adjusts depth once. An execution against a resting order counts as one mark, regardless of share size.",limit=273)
par(276,"The replay uses receive timestamps, completed events and a 9:30 a.m. to 4 p.m. New York session. It combines five 100 ms bins, resets history at the open and skips two minutes of scoring. Each date then supplies 46,560 joint forecasts. The March 9 daylight-saving change shifts the UTC open by an hour.",limit=342)
section(372,"What was fixed, and when")
table(387,['Dates in 2025','Role','Permitted use'],[
['March 3–5','Training','Fit all four conditional mean models.'],
['March 6–7','Development check','Compare fitted models on later dates.'],
['March 10–14','Mean validation','Score all frozen means across five dates.'],
['March 10–11','Calibration','Estimate dispersion and the Apple mixture weight.'],
['March 12–14','Distribution check','Score the calibrated laws with no further fitting.'],
['April 7–11, June 2–6','Proposed holdouts','Excluded from the reported results.']
],[120,122,278],26,['left']*3,highlight=(2,4),fs=10.1)
note(578,"The two March 10–14 analyses overlap. Calibration uses the first two dates only for the distribution study. The Apple extension reuses these dates after the original four-instrument results were known.",limit=619)
section(648,"Why the baseline matters")
par(659,"The seasonal baseline counts activity by time of day. The own-instrument model adds recent bid and ask executions. The pooled model also tracks average normalized activity in the other six streams. The directed model gives each source a separate weight. Comparing the last two isolates the value of knowing the source more closely than a comparison with seasonality alone.",limit=735)
page_end()
topic(3,'Primary comparison','Does the source of activity matter?',"The directed model beat the own-instrument model on every date. It beat pooled external activity on only three of five dates. The protocol named the latter comparison as primary.")
label(172,'Directed model advantage   /   March 10–14, 2025')
table(184,['Baseline','Gain per mark','95% block interval','Days won'],[
['Seasonality alone','+0.182019','[+0.158945, +0.208030]','5 of 5'],
['Own instrument','+0.003755','[+0.000521, +0.007646]','5 of 5'],
['Pooled external activity','+0.001138','[−0.001076, +0.004025]','3 of 5']],[170,101,156,93],25,highlight=(2,))
note(292,"Gain equals baseline loss minus directed loss, in nats per mark. The five-minute block intervals condition on these dates. The primary interval spans zero with one-, five- and fifteen-minute blocks.",limit=326)
section(352,"The advantage faded after the first two dates")
deltas=r['mean_comparisons']['pooled_external']['daily']
for v in [-.001,0,.001,.002,.003]:
    yy=458-18100*v;line(100,yy,558,yy,grey if v==0 else pale,1 if v==0 else .5)
    text(92,yy+3,'0' if v==0 else f'{v:+.3f}',8.4,'mono',grey,'right')
for i,v in enumerate(deltas):
    x=145+91*i;yy=458-18100*v;col=teal if v>0 else g
    rect(x-20,min(yy,458),40,abs(458-yy),col)
    text(x,yy+(-7 if v>0 else 13),f"{v:+.5f}",8.85,'mono',col,'center')
    text(x,515,'Mar '+str(10+i),9.6,'bd',body,'center')
note(530,"Daily directed gains against pooled external activity. Each date aggregates all four targets. The execution-weighted five-day estimate uses 4,013,403 marks. Giving each date equal weight yields +0.000845.",limit=570)
section(596,"Microsoft explains most of the net gain")
par(609,"Microsoft accounts for 7.6% of scored marks and 92.5% of the net log-likelihood gain against pooling. Leaving its target scores out reduces the gain to +0.000092 nats per mark. Nvidia contributes negatively. This post hoc calculation keeps the original predictors and removes only the selected target from the score.",limit=680)
note(690,"Delaying external history by five seconds costs 0.011881 nats per mark. That check tests how the frozen model uses recent activity. Common shocks or feed timing could also explain the association.",limit=730)
page_end()
topic(4,'Predictive distributions','How much variation should we allow?',"For any given mean, Poisson fixes the variance at that same value. NB2 allows the variance to increase faster than the mean, so it can assign more probability to quiet bins and bursts.")
label(171,'Joint log loss   /   March 12–14, 2025   /   lower is better')
laws=['poisson','independent_nb','instrument_gamma','market_gamma']
names=['seasonal','own','pooled_external','cross']
table(183,['Mean model','Poisson','NB2 by side','Shared by asset','Shared by market'],
    [[s]+[f"{r['distribution_loss'][k][law]:.6f}" for law in laws] for s,k in zip(['Seasonal','Own instrument','Pooled external','Directed'],names)],
    [121,77,97,110,115],25,highlight=(3,))
note(319,"Each row holds the expected count path fixed. The four laws allow no extra dispersion, eight separate shocks, four asset shocks or one market shock. Shapes were estimated separately for each row on March 10–11.",limit=357)
par(364,"With directed means, independent NB2 lowered loss from 1.605500 to 0.767097. The gain was 0.838403 nats per execution, with a conditional 95% interval of [0.798593, 0.878425]. The simpler seasonal NB2 also beat every Poisson forecast. On the same three dates, switching from pooled to directed means under NB2 saved just 0.000146 nats per mark.",limit=443)
section(466,"The intervals became much wider")
table(478,['Directed mean','90% coverage','Mean width','PIT discrepancy'],[
['Poisson','83.70%','3.64 counts','0.5548'],
['Independent NB2','95.88%','8.11 counts','0.0938'],
['Shared by asset','95.22%','7.25 counts','0.1875'],
['Shared by market','94.05%','6.26 counts','0.3178']
],[156,111,112,141],23,highlight=(1,))
par(608,"The NB2 central interval contains more observations than its nominal 90% target. Its extra width explains part of the improvement in coverage. Integer outcomes also make exact nominal coverage difficult. The randomized probability integral transform (PIT) supplies a second check [4].",limit=670)
note(688,"PIT places each count at a random position inside its forecast probability mass. Discrepancy is the average daily sum of absolute differences between the ten bin frequencies and 10%. A smaller value is better. Measures use 1,117,440 marginal count observations across 139,680 joint bins.",limit=738)
page_end()
topic(5,'New experiment   /   Apple','Do bids and asks share one shock?',"The original shared model changed both dependence and dispersion. This exploratory test holds both marginal distributions fixed and varies only the dependence between the sides.")
section(176,"A controlled comparison on the Apple replay")
par(187,"The test uses Apple’s own execution history to compare two independent shocks with a single common shock. Both models use the same Gamma shape, r = 0.26568. A third model mixes the two joint probabilities. Fitting on March 10–11 gave the common shock a weight of 9.86%. That weight describes the forecast and cannot identify the share of trades driven by a common cause.",limit=270)
label(290,'Loss per Apple execution   /   428,491 marks in 139,680 intervals')
order=['independent','shared','mixture','per_side_nb']
table(303,['Dependence model','March 12','March 13','March 14','Weighted'],
    [[t]+[f"{v['loss'][k]:.6f}" for v in a["daily"].values()]+[f"{a['loss'][k]:.6f}"] for t,k in zip(['Independent, tied shape','Shared, tied shape','Fitted mixture','Independent, separate shapes'],order)],
    [186,82,82,82,88],24,highlight=(2,),fs=10.1)
par(437,"The mixture improved on the tied independent model by 0.002074 nats per mark, about 0.24%, with a five-minute block interval of [0.001771, 0.002405]. It won on each date. Fully sharing the shock cost 0.223278 relative to independence. Using the shared model’s preferred shape still cost 0.186325.",limit=505)
section(532,"Where NB2 gained against Poisson")
label(553,"Share of Apple intervals and net improvement, grouped after scoring",color=grey)
colors=[teal,slate,orange]
for i,(name,field) in enumerate([("Intervals","bins"),("Gain in log score","gain_nats")]):
    xx=155;yy=568+i*28
    text(L,yy+14,name,10.3,'bd')
    vals=[f[field] for f in a['apple_nb_vs_poisson_by_count'].values()]
    for j,v in enumerate(vals):
        wid=(R-xx if j==2 else 411*v/sum(vals))
        rect(xx,yy,wid,20,colors[j])
        text(xx+wid/2,yy+13.65,f'{100*v/sum(vals):.1f}%',9.45,'bd',ink if j==2 else white,'center')
        xx+=wid
for i,(x,n) in enumerate([(155,'Empty'),(255,'1–9 executions'),(396,'10 or more executions')]):
    rect(x,628,9,9,colors[i]);text(x+14,636,n,9.25,'tx',body)
par(657,"Bins with at least ten visible executions accounted for <b>8.1% of intervals and 64.4% of the gain</b>. Empty bins supplied a further 26.2%. This breakdown compares separate-shape NB2 with Poisson using Apple-only means. The bin labels use realized counts and never enter the forecast.",limit=724)
page_end()
topic(6,'Interpretation and audit','What survives a replay?',"The archive covers 50 instrument-days on 20 dates. This audit replayed 35 instrument-days from source and checked the remaining 15 using archived tables.")
label(172,'Reproduction ledger   /   records include adds, cancels and annotations')
table(183,['Experiment','Archive rows','Replayed rows','Book checks repeated'],[
['February, AAPL','37,807,689','37,807,689','30 of 30'],
['March 3–7, four targets','353,006,402','353,006,402','20 of 20'],
['March 10–14, four targets','319,555,962','41,156,456','5 of 20'],
['Total','710,370,053','431,970,547','55 of 70']
],[163,108,107,142],24,highlight=(3,),fs=10.25)
par(317,"Every replayed daily member matched its provider checksum. A second reconstruction using net size changes matched the best bid, ask and displayed quantities at 55 checkpoints. Re-estimating the March model reproduced the archived file byte for byte with two numerical library threads. The February forecast and policy tables also matched.",limit=395)
par(399,"Only the Apple source archive was complete for March 10–14. Four-instrument point estimates were rebuilt from daily scores. The four-instrument intervals and dispersion estimates come from the archive. The Apple experiment recomputed both from the underlying feed.",limit=469)
section(498,"Forecast quality and trading decisions")
par(509,"An exploratory classifier scored 547,080 midpoint outcomes (up, flat or down). Its directed model edged out pooling on log loss (1.018417 versus 1.018716) but trailed on accuracy (46.40% versus 46.44%). In February’s separate quoting simulation, the fitted policy stayed flat. The study establishes no executable profit after costs.",limit=582)
section(607,"What could change the conclusion")
par(619,"Validation diagnostics record 113,455 timestamp flags and 15,034 shadow-queue priority mismatches. The latter censor hypothetical quotes. The four instruments are related, and five dates offer little evidence about other market conditions.",limit=676)
par(679,"Freeze the models and repeat the same comparisons on the two proposed weeks. Report results by week, include any reversals and test exposure to flagged records. A reversal of the NB2 gain would weaken the central finding.",limit=734)
page_end()
topic(7,'Technical appendix','Model, scoring and references',"The conditional mean uses a discrete, Hawkes-inspired count model [2]. Its probability law can change while every expected count stays fixed.")
section(170,"Strictly lagged intensities")
eq(185,r"H_k(t) = a_k H_k(t-1) + (1-a_k) Y(t-1) \qquad \lambda(t) = b(t) + \sum_k A_k H_k(t)")
par(233,"For a half-second step, a<sub>k</sub> = exp(−0.5 / τ<sub>k</sub>) with τ equal to 0.5, 2, 10 or 60 seconds. Thirteen half-hour baselines for eight marks and four 8 × 8 kernels give 360 parameters. The fit minimizes a regularized Poisson loss with nonnegative coefficients and a ridge penalty of 0.001 on normalized lag weights.",limit=297)
par(297,"Let B be the sum of the kernels and v the positive training-rate vector. The constraint Bv ≤ 0.98v bounds every row sum after scaling by diag(v). Similarity preserves eigenvalues, so the spectral radius is at most 0.98. The fitted value is 0.900429.",limit=353)
section(375,"The count law and the dependence test")
par(385,"Within group G, draw Z from a Gamma distribution with shape and rate r. Conditional on Z, each count is Poisson with mean Zλ<sub>i</sub>. Integration gives the group probability below, where N sums observed counts and M sums their means.",limit=440)
eq(446,r"p(y_G) = \frac{\Gamma(r+N)}{\Gamma(r)} \; \frac{r^r}{(r+M)^{r+N}} \; \prod_{i\in G} \frac{\lambda_i^{y_i}}{y_i!}")
par(495,"Each marginal has variance λ + λ²/r. Mixing a shared law with weight w and independent laws with weight 1 − w gives covariance wλ<sub>1</sub>λ<sub>2</sub>/r. Both components have the same means and NB2 marginals. For the shared law the implementation also checks an NB2 total with a binomial split.",limit=551)
section(571,"Scoring and conditional uncertainty")
par(582,"Sum the negative natural log of each joint probability and divide by the total number of visible marks [3]. This normalization ranks models on an identical sample. For each of 4,000 resamples, draw fixed five-minute blocks within each day, retaining all instruments together. Recompute the ratio and use its 2.5th and 97.5th percentiles. The last block can be shorter.",size=10.55,lh=14,limit=641)
line(L,650,R,650)
refs=[
("1   Databento. Nasdaq TotalView–ITCH specifications and message normalization.","https://databento.com/docs/datasets/xnas-itch"),
("2   Bacry, Mastromatteo & Muzy (2015). Hawkes processes in finance.","https://arxiv.org/abs/1502.04592"),
("3   Gneiting & Raftery (2007). Strictly proper scoring rules, prediction, and estimation.","https://doi.org/10.1198/016214506000001437"),
("4   Czado, Gneiting & Held (2009). Predictive model assessment for count data.","https://doi.org/10.1111/j.1541-0420.2009.01191.x")]
for i,(n,url) in enumerate(refs):link(L,666+i*15,n,url)
note(722,"Independent student work. AI tools assisted with code, analysis and drafting. The paper has not undergone peer review.")
page_end()
c.save()
