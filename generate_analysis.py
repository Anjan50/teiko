"""Generate reproducible tables, statistics, and a responder-comparison SVG."""
import csv, math, sqlite3
from pathlib import Path
from load_data import DATABASE

ROOT = Path(__file__).resolve().parent; OUTPUT = ROOT / "outputs"
POPULATIONS = ["b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte"]

def rows(conn, sql):
    cur = conn.execute(sql); return [dict(zip([c[0] for c in cur.description], r)) for r in cur.fetchall()]
def write_csv(path, data):
    with path.open("w", newline="", encoding="utf-8") as f:
        if data:
            w = csv.DictWriter(f, fieldnames=data[0]); w.writeheader(); w.writerows(data)
def quantile(xs, q):
    i=(len(xs)-1)*q; lo=int(i); hi=math.ceil(i); return xs[lo] if lo == hi else xs[lo]+(xs[hi]-xs[lo])*(i-lo)
def mann_whitney(a, b):
    """Two-sided U test using a tie-corrected normal approximation."""
    combined=sorted([(x,0) for x in a]+[(x,1) for x in b]); ranked=[]; ties=0; i=0
    while i < len(combined):
        j=i+1
        while j < len(combined) and combined[j][0] == combined[i][0]: j+=1
        rank=(i+1+j)/2; ranked.extend((rank, combined[k][1]) for k in range(i,j)); ties += (j-i)**3-(j-i); i=j
    na,nb=len(a),len(b); u=sum(r for r,g in ranked if g==0)-na*(na+1)/2; mean=na*nb/2
    variance=na*nb/12*((na+nb+1)-ties/((na+nb)*(na+nb-1)))
    return u, math.erfc((abs(u-mean)-.5)/math.sqrt(2*variance))
def boxplot(groups):
    all_values=[v for g in groups.values() for v in g]; maximum=max(all_values)*1.08; y=lambda v:455-v/maximum*365
    out=['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="550"><style>text{font-family:Arial;font-size:12px}.l{font-size:11px}.t{font-size:17px;font-weight:bold}</style><rect width="100%" height="100%" fill="white"/><text class="t" x="55" y="28">Melanoma PBMC — miraclib responders vs non-responders</text>']
    for tick in range(6):
        v=maximum*tick/5; py=y(v); out.append(f'<line x1="55" y1="{py}" x2="1070" y2="{py}" stroke="#e5e7eb"/><text x="8" y="{py+4}">{v:.1f}</text>')
    colors={'yes':'#16803c','no':'#b42318'}
    for i,((pop,response),values) in enumerate(groups.items()):
        values=sorted(values); q1,med,q3=(quantile(values,q) for q in (.25,.5,.75)); low,high=values[0],values[-1]; x=95+i*96; c=colors[response]
        out += [f'<line x1="{x}" y1="{y(low)}" x2="{x}" y2="{y(high)}" stroke="#374151"/><line x1="{x-11}" y1="{y(low)}" x2="{x+11}" y2="{y(low)}" stroke="#374151"/><line x1="{x-11}" y1="{y(high)}" x2="{x+11}" y2="{y(high)}" stroke="#374151"/><rect x="{x-22}" y="{y(q3)}" width="44" height="{y(q1)-y(q3)}" fill="{c}" fill-opacity=".7"/><line x1="{x-22}" y1="{y(med)}" x2="{x+22}" y2="{y(med)}" stroke="#111827" stroke-width="2"/><text class="l" transform="translate({x-6},490) rotate(50)">{pop.replace("_"," ")}</text><text class="l" x="{x-9}" y="474" fill="{c}">{response}</text>']
    out += ['<text x="5" y="65" transform="rotate(-90 15,260)">Relative frequency (%)</text></svg>']; (OUTPUT/'responder_vs_nonresponder_boxplot.svg').write_text('\n'.join(out),encoding='utf-8')
def main():
    if not DATABASE.exists(): raise FileNotFoundError('Run python load_data.py first.')
    OUTPUT.mkdir(exist_ok=True)
    with sqlite3.connect(DATABASE) as conn:
        summary=rows(conn,'SELECT sample,total_count,population,count,percentage FROM sample_population_summary ORDER BY sample,population'); write_csv(OUTPUT/'sample_population_summary.csv',summary)
        comp=rows(conn,"SELECT population,response,percentage FROM sample_population_summary WHERE lower(indication)='melanoma' AND treatment='miraclib' AND sample_type='PBMC' AND response IN ('yes','no')")
        groups={(p,r):[] for p in POPULATIONS for r in ('yes','no')}
        for r in comp: groups[(r['population'],r['response'])].append(r['percentage'])
        stats=[]
        for p in POPULATIONS:
            yes,no=groups[(p,'yes')],groups[(p,'no')]; u,pval=mann_whitney(yes,no); stats.append({'population':p,'responders_n':len(yes),'non_responders_n':len(no),'responder_median_percentage':quantile(sorted(yes),.5),'non_responder_median_percentage':quantile(sorted(no),.5),'test':'Mann-Whitney U (two-sided, normal approximation)','statistic':u,'p_value':pval,'significant_at_0_05':pval<.05})
        write_csv(OUTPUT/'responder_frequency_statistics.csv',stats); boxplot(groups)
        subset=rows(conn,"SELECT DISTINCT sample,project,subject,response,gender FROM sample_population_summary WHERE lower(indication)='melanoma' AND sample_type='PBMC' AND treatment='miraclib' AND time_from_treatment_start=0")
        for key,file,label in [('project','baseline_samples_by_project.csv','sample_count'),('response','baseline_subjects_by_response.csv','subject_count'),('gender','baseline_subjects_by_gender.csv','subject_count')]:
            tally={}
            for r in subset: tally.setdefault(r[key],set() if key!='project' else 0); tally[r[key]]=tally[r[key]]+1 if key=='project' else tally[r[key]]|{r['subject']}
            write_csv(OUTPUT/file,[{key:k,label:len(v) if isinstance(v,set) else v} for k,v in sorted(tally.items(),key=lambda x:str(x[0]))])
        avg=conn.execute("SELECT AVG(count) FROM sample_population_summary WHERE lower(indication)='melanoma' AND gender='M' AND response='yes' AND time_from_treatment_start=0 AND population='b_cell'").fetchone()[0]
        (OUTPUT/'subset_answer.txt').write_text(f'Average B cells for responding melanoma males at time=0: {avg:.2f}\n',encoding='utf-8')
    print(f'Analysis outputs written to {OUTPUT}')
if __name__ == '__main__': main()
