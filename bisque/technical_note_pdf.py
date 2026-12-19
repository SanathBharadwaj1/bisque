"""Generate the aggregate-only v0.6 technical note; no licensed records."""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,Image,PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import argparse

def build(root,dest):
    root=Path(root);dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    navy=colors.HexColor('#172A38');teal=colors.HexColor('#266A67');muted=colors.HexColor('#526473');pale=colors.HexColor('#EEF3F3');line=colors.HexColor('#D7E1E2')
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='TitleB',fontName='Helvetica-Bold',fontSize=24,leading=28,textColor=navy,spaceAfter=13))
    styles.add(ParagraphStyle(name='KickerB',fontName='Helvetica-Bold',fontSize=9,leading=12,textColor=teal,spaceAfter=8))
    styles.add(ParagraphStyle(name='HeadingB',fontName='Helvetica-Bold',fontSize=17,leading=21,textColor=navy,spaceAfter=9))
    styles.add(ParagraphStyle(name='SubB',fontName='Helvetica-Bold',fontSize=12,leading=15,textColor=teal,spaceBefore=9,spaceAfter=5))
    styles.add(ParagraphStyle(name='BodyB',fontName='Helvetica',fontSize=10.3,leading=14.1,textColor=navy,spaceAfter=7))
    styles.add(ParagraphStyle(name='SmallB',fontName='Helvetica',fontSize=8.6,leading=11.5,textColor=muted,spaceAfter=5))
    styles.add(ParagraphStyle(name='FormulaB',fontName='Courier',fontSize=9.2,leading=13,textColor=navy,backColor=pale,borderPadding=7,spaceBefore=3,spaceAfter=8))
    styles.add(ParagraphStyle(name='CellB',fontName='Helvetica',fontSize=9,leading=12,textColor=navy))
    styles.add(ParagraphStyle(name='HeadCellB',fontName='Helvetica-Bold',fontSize=9,leading=12,textColor=colors.white))
    story=[]
    def p(t,st='BodyB'):story.append(Paragraph(t,styles[st]))
    def table(rows,widths):
        rr=[[Paragraph(str(c),styles['HeadCellB' if i==0 else 'CellB']) for c in row] for i,row in enumerate(rows)]
        t=Table(rr,colWidths=widths,repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,pale]),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,-1),(-1,-1),.5,line)]))
        story.append(t);story.append(Spacer(1,8))
    def fig(name,width=7.05*inch):
        im=Image(str(root/'figures'/name));im.drawHeight=im.imageHeight/im.imageWidth*width;im.drawWidth=width;story.append(im);story.append(Spacer(1,5))
    def new():story.append(PageBreak())
    p('BISQUE / RESEARCH NOTE 06', 'KickerB')
    p('Cross-asset order flow, timing and predictive uncertainty','TitleB')
    p('Chronological replication and Gamma-Poisson calibration on Nasdaq MBO data | December 18, 2026 | Independent, unreviewed technical note','SmallB')
    p('Abstract','SubB')
    p('We test whether directed cross-instrument execution histories contain incremental predictive information beyond common activity and ask whether a calibrated predictive distribution improves a frozen conditional mean model. A 360-parameter stable multiscale count process is estimated on March 3-5, checked on March 6-7, and scored without refitting on March 10-14. Directed cross-excitation improves on within-instrument forecasts on all five validation dates, but its gain over pooled external activity is inconclusive. Independent Gamma-Poisson (NB2) calibration reduces negative joint log score by 52.2% against the identical Poisson means over March 12-14. Shared Gamma coupling fares worse. A separate price-direction diagnostic yields modest incremental log-score gains without establishing execution profitability.')
    p('Research design','SubB')
    table([['Partition','Dates (2025)','Purpose'],['Development fit','Mar 3-5','Freeze v0.5 mean parameters'],['Development check','Mar 6-7','Sanity check, not final test'],['Validation','Mar 10-14','Five-date frozen mean replication'],['Calibration / check','Mar 10-11 / Mar 12-14','Fit dispersion / score three later dates'],['Final holdouts','Apr 7-11 / Jun 2-6','Not acquired or evaluated']],[1.57*inch,1.71*inch,3.77*inch])
    p('Data and engineering','SubB')
    p('<b>710,370,053</b> normalized records across v0.4-v0.6; <b>50</b> instrument-days; <b>70/70</b> independently reconstructed book checkpoints. The new validation week alone comprises 319.6M source records across AAPL, MSFT, NVDA and QQQ. The C++20 replay maintains per-order state, price-level sums, completed-event boundaries and timestamp integrity. All 20 daily source checksums matched; the 09:35 reconstructed book tops matched the separate signed-level audit. No proprietary per-event or per-grid data are redistributed.')
    p('Scope: one exchange, related instruments and closely spaced calendar dates. A source record may be an add, cancel, fill annotation or other normalization message; it is not necessarily an execution. This project does not demonstrate live returns.','SmallB')
    new()
    p('01 / MODEL AND ESTIMATION','KickerB');p('Stable conditional means and exact predictive distributions','HeadingB')
    p('Multiscale conditional count model','SubB')
    p('For eight visible execution-side marks, let Y[t] denote half-second counts. Four decay scales (0.5, 2, 10, 60 s) define strictly predictable features. The 13 half-hour seasonal baselines guard against intraday confounding. A[ k ] has nonnegative entries and is estimated by constrained regularized likelihood on development dates [1,2].')
    p('H[k,t] = exp(-Delta/tau[k]) H[k,t-1]<br/>         + (1-exp(-Delta/tau[k])) Y[t-1]<br/>lambda[t] = mu[regime] + sum_k A[k] H[k,t]','FormulaB')
    p('Let B = sum of A[k], and let w be the positive training-rate vector. Restrict B w &lt;= 0.98 w. Diagonal similarity by diag(w) bounds the maximum row norm and hence the spectral radius. The fitted full model has spectral radius 0.900429. The model is a discrete conditional count process inspired by Hawkes dynamics, not exact continuous-time likelihood inference.')
    p('Gamma-Poisson predictive law','SubB')
    p('For a group G of marks, introduce a mean-one random multiplier Z with Gamma(shape=a, rate=a). Conditional on Z, counts are independent Poisson(Z lambda[i]). Integrating Z gives an exact negative multinomial law, where N is total observed group count and M is total conditional mean.')
    p('p(y | lambda,a) = Gamma(a+N)/Gamma(a)<br/> * a^a/(a+M)^(a+N) * product_i(lambda[i]^y[i]/y[i]!)','FormulaB')
    p('By total expectation and variance, E[Y_i]=lambda_i, Var[Y_i]=lambda_i+lambda_i^2/a. For distinct marks sharing the same latent multiplier, Cov(Y_i,Y_j)=lambda_i lambda_j/a; otherwise covariance is zero under this model. Singleton groups are NB2. Estimate log-shape only on March 10-11; hold all conditional means fixed. The distribution is scored by exact predictive log likelihood, including zero-count bins [3].')
    p('Inference','SubB')
    p('We resample paired contiguous 5-minute blocks within dates, jointly over instruments. The statistic is the score difference divided by execution count. This gives descriptive conditional intervals; the observed dates are not independent samples of all market regimes. One- and 15-minute sensitivity checks support the same qualitative result [4].')
    new()
    p('02 / CHRONOLOGICAL REPLICATION','KickerB');p('External histories add information, but complexity has diminishing returns','HeadingB')
    p('The archived model artifact was SHA-256 verified before validation replay. Scores on 4,013,403 visible executions use identical bins and no refitting. The strongest primary contrast is directed versus pooled external activity.')
    table([['Baseline','Gain (nats/mark)','Conditional interval','Days'],['Seasonal Poisson','0.182019','[0.158945, 0.208030]','5/5'],['Within-instrument','0.003755','[0.000521, 0.007646]','5/5'],['Pooled external','0.001138','[-0.001076, 0.004025]','3/5']],[2.0*inch,1.38*inch,2.78*inch,.89*inch])
    fig('frozen_and_timing.png')
    p('Timing ablation','SubB')
    p('Hold fitted coefficients and own-instrument history fixed; lag only the external histories by 5, 30 or 120 seconds. Live external histories win on each of the five dates for every latency ablation, with gains 0.011881, 0.015391 and 0.015134 nats per execution. This strengthens the case that temporal alignment matters. It is not causal identification: common news, correlated products, residual activity and omitted order-book state can also produce these associations.')
    p('What did not generalize?','SubB')
    p('The four-instrument March 6-7 development check gained 0.008627 nats/mark over pooled activity. The subsequent untouched validation mean-gain estimate is much smaller and its conditional interval includes zero. A principled research process reports this attenuation rather than selecting only favorable dates.')
    new()
    p('03 / DISTRIBUTIONAL CALIBRATION','KickerB');p('Better uncertainty estimates matter more than added directed complexity','HeadingB')
    p('Only dispersion parameters are estimated on March 10-11. Evaluate the same frozen cross conditional means on March 12-14, 1,983,970 visible executions. Lower negative joint log score is better; it is not an investment return.')
    table([['Predictive distribution','Negative log score','90% marginal coverage'],['Independent Poisson','1.605500','83.70%'],['Independent NB2','0.767097','95.88%'],['Instrument-shared Gamma','0.926802','95.22%'],['Market-shared Gamma','1.120068','94.05%']],[2.8*inch,2.02*inch,2.23*inch])
    fig('distribution_and_pit.png')
    p('Interpretation','SubB')
    p('Independent NB2 reduces negative log score 52.22% relative to Poisson; the gain is 0.838403 nats/execution with conditional interval [0.798593, 0.878425]. The randomized PIT decile L1 discrepancy falls from 0.5548 to 0.0938. Nominal 90% intervals become wider (8.11 vs 3.64 counts) and conservatively overcover. Shared multiplier models improve on Poisson but underperform independent NB2, indicating a single shared multiplicative shock is overly restrictive here. Relative conditional second-moment error remains 0.809 for NB2; distributional misspecification persists.')
    new()
    p('04 / PRICE DIRECTION AND RESEARCH LIMITATIONS','KickerB');p('A small incremental price signal is not an executable edge','HeadingB')
    p('Additional exploratory diagnostic: per-symbol ridge softmax predicts down/flat/up midpoint direction over the next 500 ms. Fit and standardize on March 10-11; score 547,080 decisions on March 12-14. The directed baseline adds frozen intensity imbalance/total to the same own-flow and book features; the pooled model has the same feature count.')
    fig('direction.png')
    p('The directed classifier reduces log loss from 1.057390 (book) to 1.018417, with a 0.002948 gain against own-flow and just 0.000300 against pooled external. Its accuracy, 46.40%, is slightly below pooled external (46.44%). These are probability forecasts, not evidence of trading profitability. The separate v0.4 shadow-quoting experiment found that optimized policies abstained from flat.')
    p('Limitations and next test','SubB')
    p('Restricted to closely spaced dates and four related Nasdaq instruments. Timestamp quality flags, dependence, price impact, hidden priority and model misspecification remain. Final April and June holdouts are unobserved; freeze the complete candidate specification and compare the simpler independent NB2 plus own/pooled mean against the full cross model before final evaluation. The repository contains aggregate outputs, mathematical derivations, unit tests, manifests and local replay scripts.')
    p('Selected references','SubB')
    p('[1] Bacry, Mastromatteo &amp; Muzy (2015). Hawkes processes in finance. arXiv:1502.04592.<br/>[2] Bacry &amp; Muzy (2013). Hawkes model for price and trades high-frequency dynamics. arXiv:1301.1135.<br/>[3] Gneiting &amp; Raftery (2007). Strictly proper scoring rules. JASA. doi:10.1198/016214506000001437.<br/>[4] Politis &amp; Romano (1994). The stationary bootstrap. JASA. doi:10.1080/01621459.1994.10476870. General dependent-resampling context; we use fixed blocks.<br/>Data definitions: Databento XNAS.ITCH/MBO documentation (databento.com/docs).','SmallB')
    def page(canvas,doc):
        w,h=doc.pagesize;canvas.setStrokeColor(line);canvas.line(.72*inch,.57*inch,w-.72*inch,.57*inch)
        canvas.setFillColor(muted);canvas.setFont('Helvetica',8);canvas.drawString(.72*inch,.39*inch,'BISQUE  /  VERSION 0.6  /  INDEPENDENT TECHNICAL NOTE');canvas.drawRightString(w-.72*inch,.39*inch,str(doc.page))
    doc=SimpleDocTemplate(str(dest),pagesize=(8.5*inch,11*inch),leftMargin=.72*inch,rightMargin=.72*inch,topMargin=.65*inch,bottomMargin=.75*inch,title='Bisque: Cross-asset order flow, timing and predictive uncertainty',author='Bisque research project')
    doc.build(story,onFirstPage=page,onLaterPages=page)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--results',default='results/v06');p.add_argument('--output',required=True);a=p.parse_args();build(a.results,a.output)
