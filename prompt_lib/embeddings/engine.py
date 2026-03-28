from sentence_transformers import SentenceTransformer
import os
import logging
from prompt_lib.config import settings

logger = logging.getLogger(__name__)

class EmbeddingEngine:
    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(EmbeddingEngine, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        if self._model is None:
            # We lazy-load the model since it takes a moment to initialize
            logger.info(f"Loading sentence-transformers model: {settings.embedding_model}")
            # Setting environment variables to suppress some warnings
            os.environ["TOKENIZERS_PARALLELISM"] = "false"
            self._model = SentenceTransformer(settings.embedding_model)
            logger.info("Embedding model loaded successfully.")

    def get_embedding(self, text: str) -> list[float]:
        """
        Generates a semantic embedding vector for a given text.
        Returns a list of floats (usually 384 dimensions for all-MiniLM-L6-v2)
        """
        if not text:
            return []
            
        # The encode method returns a numpy array, we convert to standard Python float list
        vector = self._model.encode(text)
        return [float(x) for x in vector]

# Singleton instance
engine = EmbeddingEngine()

def get_embedding(text: str) -> list[float]:
    return engine.get_embedding(text)
