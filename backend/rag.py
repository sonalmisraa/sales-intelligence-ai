"""Local semantic retrieval over demonstration product documents."""
import os
from pathlib import Path
import numpy as np
import faiss
from fastembed import TextEmbedding
from hybrid import combine

class KnowledgeBase:
    def __init__(self, directory):
        self.chunks = []
        for path in sorted(Path(directory).glob('*.md')):
            for i, paragraph in enumerate(path.read_text(encoding='utf-8').split('\n\n')):
                paragraph = paragraph.strip()
                if paragraph:
                    self.chunks.append({'source': f'{path.name}#{i+1}', 'text': paragraph})
        if not self.chunks:
            raise ValueError('No knowledge documents found')
        self.model = TextEmbedding(model_name='BAAI/bge-small-en-v1.5', cache_dir=os.getenv('EMBEDDING_CACHE','/app/.embedding-cache'), threads=2)
        vectors = np.ascontiguousarray(list(self.model.embed([c['text'] for c in self.chunks])), dtype=np.float32)
        faiss.normalize_L2(vectors)
        self.index = faiss.IndexFlatIP(vectors.shape[1])
        self.index.add(vectors)

    def search(self, query, k=3):
        vector = np.ascontiguousarray(list(self.model.query_embed(query)), dtype=np.float32)
        faiss.normalize_L2(vector)
        scores, ids = self.index.search(vector, len(self.chunks))
        semantic = {int(i):float(s) for s,i in zip(scores[0],ids[0]) if i >= 0}
        ranked = combine(query, [c['text'] for c in self.chunks], semantic, k)
        return [{**self.chunks[i], 'score':round(semantic[i],4), 'hybrid_score':round(f,4), 'bm25_score':round(b,4)} for i,f,b in ranked]
