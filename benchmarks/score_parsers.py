"""Score PDF-parser outputs (Markdown files) on display equations, tables and artefacts.

Usage: python benchmarks/score_parsers.py <dir with <parser>.md outputs> <out.csv>
The equation patterns and tables are specific to the 4-page sample used in docs/BENCHMARKS.md;
adapt EQ and the table_ok() probes for your own sample.
"""
import os
import re, csv, sys
def norm(t):
    t=re.sub(r"\\[()\[\]]","",t)
    t=re.sub(r"\\(text|mathrm|operatorname|left|right|quad|qquad|displaystyle)","",t)
    t=re.sub(r"\\[,;! ]","",t)
    for ch in "{} \t\n$": t=t.replace(ch,"")
    return t.replace("\\widehat","\\hat").replace("\\varphi","\\phi").replace("\\dots","\\cdots")
EQ={
 "BIC": [r"BIC\(G\)=-2\\logL\(\\hat\\theta_G;D\)\+k_G\\logn"],
 "NOTEARS": [r"\\min_?W", r"\\lambda\\\|W\\\|_1", r"h\(W\)=tr\(e\^W\\circW\)-d=0"],
 "ROUGE-N": [r"ROUGE-N=\\frac", r"Count_match\(gram_n\)", r"Count\(gram_n\)"],
 "BERTScore": [r"cos\(e_g,e_r\)"],
 "SBERT": [r"cos\(s_g,s_r\)"],
 "Linear interpolation": [r"y_t=y_t_?1\+\\frac", r"t-t_?1", r"\(y_t_?2-y_t_?1\)"],
 "SARIMA": [r"\\phi_p\(B\^S\)\\phi_P\(B\)\(1-B\^S\)\^D\(1-B\^S\)\^d=\\Theta_Q\(B\^S\)\\theta_q\(B\)a_t"],
}
def table_ok(t, a, b):
    rows = re.split(r"</tr>", t.replace("\n", " ")) if "<td" in t else []
    rows += [l for l in t.split("\n") if "|" in l]
    return any(a in r and b in r for r in rows)
TIMES={"pymupdf4llm":3.7,"docling":29.8,"docling_formula":236.0,"granite_mlx":26.0,"paddleocr_vl":8.2,"chandra2":43.7}
NAMES={"pymupdf4llm":"PyMuPDF4LLM","docling":"Docling (standard)","docling_formula":"Docling + formula model","granite_mlx":"Granite-Docling (MLX)","paddleocr_vl":"PaddleOCR-VL 1.6 (MLX)","chandra2":"Chandra OCR 2 (MLX)"}
rows=[]
for k in TIMES:
    raw=open(os.path.join(sys.argv[1], f"{k}.md")).read(); n=norm(raw)
    eq={e: all(re.search(p,n) for p in pats) for e,pats in EQ.items()}
    t2=table_ok(raw,"CI Tests","Fisher"); t1=table_ok(raw,"(2,0,0)(2,1,0)","(0,1,1)(0,1,2)")
    noise=len(re.findall(r"^\s*\d{1,2}\s*$", raw, re.M))
    rows.append(dict(parser=NAMES[k], display_equations_correct=sum(eq.values()), display_equations_total=len(EQ),
        tables_correct=int(t1)+int(t2), tables_total=2, line_number_artifacts=noise,
        seconds_4_pages=TIMES[k], seconds_per_page=round(TIMES[k]/4,1), **{f"eq_{e.replace(' ','_')}":int(v) for e,v in eq.items()}))
    print(f"{NAMES[k]:28s} eq {sum(eq.values())}/{len(EQ)}  tables {int(t1)+int(t2)}/2  noise={noise:2d}  missed={[e for e,v in eq.items() if not v]}")
with open(sys.argv[2],"w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
