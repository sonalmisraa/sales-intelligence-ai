"""Small-catalogue BM25 with morphology normalization and reciprocal rank fusion."""
import math,re
from collections import Counter

def tokens(text):
    aliases={'automates':'automate','automated':'automate','automation':'automate','automating':'automate','workflows':'workflow','integrations':'integration','users':'user','plans':'plan','discounts':'discount'}
    return [aliases.get(t,t) for t in re.findall(r'[a-z0-9]+',text.lower())]

def bm25(query, documents):
    docs=[Counter(tokens(d)) for d in documents]; n=len(docs)
    avg=sum(map(lambda d:sum(d.values()),docs))/max(n,1) or 1
    out=[]
    for d in docs:
        score=0
        for t in set(tokens(query)):
            df=sum(t in x for x in docs); f=d[t]
            if f: score+=math.log(1+(n-df+.5)/(df+.5))*f*2.2/(f+1.2*(.25+.75*sum(d.values())/avg))
        out.append(score)
    return out

def combine(query, documents, semantic, k=3):
    lexical=bm25(query,documents)
    sr={i:r for r,i in enumerate(sorted(range(len(documents)),key=lambda i:semantic[i],reverse=True),1)}
    lr={i:r for r,i in enumerate(sorted((i for i in range(len(documents)) if lexical[i]>0),key=lambda i:lexical[i],reverse=True),1)}
    # Small catalogue: prioritize explicit keyword matches while retaining semantic recall.
    fused={i:1/(10+sr[i])+(1.5/(10+lr[i]) if i in lr else 0) for i in sr}
    return [(i,fused[i],lexical[i]) for i in sorted(fused,key=fused.get,reverse=True)[:k]]
