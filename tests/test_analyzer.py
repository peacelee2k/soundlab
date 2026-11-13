import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.collector import MusicDataCollector, TrackContext
from app.core.analyzer import MusicAnalyzer
from app.core.models import EvidenceStatus, MusicAnalysisResult

class TestMusicAnalysisEngine(unittest.TestCase):
    def setUp(self):
        self.collector = MusicDataCollector()
        self.analyzer = MusicAnalyzer()

    def test_nirvana_collection_and_analysis(self):
        ctx = self.collector.collect("Smells Like Teen Spirit", "Nirvana")
        self.assertTrue(len(ctx.facts) > 0)
        
        result = self.analyzer.analyze(ctx)
        self.assertIsInstance(result, MusicAnalysisResult)
        self.assertEqual(result.track_title, "Smells Like Teen Spirit")
        
        # 팩트와 추정 분리 검증
        self.assertEqual(result.production.producer_engineer.status, EvidenceStatus.FACT)
        self.assertIn("Butch Vig", result.production.producer_engineer.content)
        self.assertEqual(result.harmony.key.status, EvidenceStatus.INFERRED)
        self.assertTrue(len(result.key_sounds) >= 1)

    def test_take_on_me_analysis(self):
        ctx = self.collector.collect("Take On Me", "A-ha")
        result = self.analyzer.analyze(ctx)
        self.assertTrue(any("synth" in ks.instrument_type.lower() for ks in result.key_sounds))

    def test_billie_jean_analysis(self):
        ctx = self.collector.collect("Billie Jean", "Michael Jackson")
        result = self.analyzer.analyze(ctx)
        self.assertTrue(any("bass" in ks.instrument_type.lower() for ks in result.key_sounds))

if __name__ == "__main__":
    unittest.main()
