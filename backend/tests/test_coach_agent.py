"""
Unit tests for Coach Agent
Tests the rule-based 3×3 coaching matrix
"""
import pytest
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.coach_agent import (
    get_pace_bucket,
    get_tension_bucket,
    select_cue,
    COACHING_MATRIX,
    PACE_SLOW_THRESHOLD,
    PACE_FAST_THRESHOLD,
    TENSION_LOW_THRESHOLD,
    TENSION_OK_LOWER,
    TENSION_OK_UPPER,
    TENSION_HIGH_THRESHOLD
)


class TestPaceBuckets:
    """Test pace classification"""
    
    def test_slow_pace_lower_bound(self):
        """Test very slow pace"""
        assert get_pace_bucket(50) == "slow"
    
    def test_slow_pace_at_threshold(self):
        """Test pace just below slow threshold"""
        assert get_pace_bucket(104) == "slow"
    
    def test_ok_pace_lower_bound(self):
        """Test pace just above slow threshold"""
        assert get_pace_bucket(105) == "ok"
    
    def test_ok_pace_middle(self):
        """Test middle of ok range"""
        assert get_pace_bucket(130) == "ok"
    
    def test_ok_pace_upper_bound(self):
        """Test pace just below fast threshold"""
        assert get_pace_bucket(155) == "ok"
    
    def test_fast_pace_at_threshold(self):
        """Test pace just above fast threshold"""
        assert get_pace_bucket(156) == "fast"
    
    def test_fast_pace_upper_bound(self):
        """Test very fast pace"""
        assert get_pace_bucket(200) == "fast"


class TestTensionBuckets:
    """Test tension classification"""
    
    def test_low_tension_lower_bound(self):
        """Test very low tension"""
        assert get_tension_bucket(0.0) == "low"
    
    def test_low_tension_at_threshold(self):
        """Test tension just below low threshold"""
        assert get_tension_bucket(0.29) == "low"
    
    def test_ok_tension_lower_bound(self):
        """Test tension at ok lower bound"""
        assert get_tension_bucket(0.35) == "ok"
    
    def test_ok_tension_middle(self):
        """Test middle of ok range"""
        assert get_tension_bucket(0.50) == "ok"
    
    def test_ok_tension_upper_bound(self):
        """Test tension at ok upper bound"""
        assert get_tension_bucket(0.60) == "ok"
    
    def test_high_tension_at_threshold(self):
        """Test tension just above high threshold"""
        assert get_tension_bucket(0.66) == "high"
    
    def test_high_tension_upper_bound(self):
        """Test very high tension"""
        assert get_tension_bucket(1.0) == "high"
    
    def test_edge_case_low_to_ok(self):
        """Test edge case between low and ok (0.30-0.35)"""
        result = get_tension_bucket(0.32)
        assert result in ["low", "ok"]  # Implementation maps to "ok"
    
    def test_edge_case_ok_to_high(self):
        """Test edge case between ok and high (0.60-0.65)"""
        result = get_tension_bucket(0.63)
        assert result in ["ok", "high"]  # Implementation maps to "ok"


class TestCoachingMatrix:
    """Test coaching cue selection"""
    
    def test_all_combinations_exist(self):
        """Ensure all 9 combinations have cues"""
        pace_buckets = ["slow", "ok", "fast"]
        tension_buckets = ["low", "ok", "high"]
        
        for pace in pace_buckets:
            for tension in tension_buckets:
                key = (pace, tension)
                assert key in COACHING_MATRIX, f"Missing key: {key}"
                assert len(COACHING_MATRIX[key]) > 0, f"Empty cues for {key}"
    
    def test_cue_length_limit(self):
        """Ensure all cues are <= 12 words"""
        for key, cues in COACHING_MATRIX.items():
            for cue in cues:
                word_count = len(cue.split())
                assert word_count <= 12, f"Cue too long ({word_count} words): {cue}"
    
    def test_cues_not_empty(self):
        """Ensure no cues are empty strings"""
        for key, cues in COACHING_MATRIX.items():
            for cue in cues:
                assert len(cue.strip()) > 0, f"Empty cue in {key}"
    
    def test_slow_low_tension(self):
        """Test cue for slow pace, low tension"""
        cue = select_cue("slow", "low")
        assert isinstance(cue, str)
        assert len(cue) > 0
        # Should encourage speeding up
        assert any(word in cue.lower() for word in ["increase", "speed", "pace", "faster", "pick up"])
    
    def test_slow_high_tension(self):
        """Test cue for slow pace, high tension"""
        cue = select_cue("slow", "high")
        assert isinstance(cue, str)
        # Should address breathing first
        assert any(word in cue.lower() for word in ["breathe", "relax", "calm"])
    
    def test_ok_ok_tension(self):
        """Test cue for ok pace, ok tension (ideal)"""
        cue = select_cue("ok", "ok")
        assert isinstance(cue, str)
        # Should be encouraging
        assert any(word in cue.lower() for word in ["great", "good", "excellent", "perfect", "keep", "maintain"])
    
    def test_fast_high_tension(self):
        """Test cue for fast pace, high tension"""
        cue = select_cue("fast", "high")
        assert isinstance(cue, str)
        # Should address both issues
        assert any(word in cue.lower() for word in ["pause", "slow", "breathe", "stop"])
    
    def test_fast_low_tension(self):
        """Test cue for fast pace, low tension"""
        cue = select_cue("fast", "low")
        assert isinstance(cue, str)
        # Should suggest slowing down
        assert any(word in cue.lower() for word in ["slow", "reduce", "pace"])
    
    def test_cue_rotation(self):
        """Test that repeated calls cycle through options"""
        pace, tension = "ok", "ok"
        options = COACHING_MATRIX[(pace, tension)]
        
        if len(options) > 1:
            cues = [select_cue(pace, tension) for _ in range(len(options) * 2)]
            # Should see all options at least once
            unique_cues = set(cues)
            assert len(unique_cues) >= min(2, len(options))


class TestEdgeCases:
    """Test edge cases and error handling"""
    
    def test_invalid_bucket_combination(self):
        """Test selecting cue with invalid bucket falls back to default"""
        # Should fall back to ("ok", "ok")
        cue = select_cue("invalid", "invalid")
        assert isinstance(cue, str)
        assert len(cue) > 0
    
    def test_extreme_pace_values(self):
        """Test extreme pace values"""
        assert get_pace_bucket(0) == "slow"
        assert get_pace_bucket(300) == "fast"
    
    def test_extreme_tension_values(self):
        """Test extreme tension values"""
        assert get_tension_bucket(-0.1) == "low"  # Negative (shouldn't happen)
        assert get_tension_bucket(1.5) == "high"  # > 1.0 (shouldn't happen)


class TestCoachingLogic:
    """Test overall coaching logic"""
    
    def test_appropriate_cue_for_scenario(self):
        """Test that cues are appropriate for various scenarios"""
        scenarios = [
            # (pace_wpm, tension, expected_theme)
            (90, 0.2, ["increase", "speed", "pace"]),  # Slow and calm
            (170, 0.8, ["pause", "breathe", "slow"]),  # Fast and stressed
            (130, 0.5, ["great", "good", "keep"]),     # Ideal
            (100, 0.7, ["breathe", "relax"]),          # Slow but tense
            (160, 0.3, ["slow", "reduce"]),            # Fast but calm
        ]
        
        for pace, tension, expected_words in scenarios:
            pace_bucket = get_pace_bucket(pace)
            tension_bucket = get_tension_bucket(tension)
            cue = select_cue(pace_bucket, tension_bucket)
            
            # Check that cue contains at least one expected word
            cue_lower = cue.lower()
            has_expected = any(word in cue_lower for word in expected_words)
            assert has_expected, f"Cue '{cue}' doesn't match scenario (pace={pace}, tension={tension})"
    
    def test_consistency(self):
        """Test that same inputs produce consistent outputs"""
        for _ in range(3):
            pace_bucket = get_pace_bucket(130)
            tension_bucket = get_tension_bucket(0.5)
            assert pace_bucket == "ok"
            assert tension_bucket == "ok"


class TestThresholds:
    """Test threshold constants"""
    
    def test_pace_thresholds_ordered(self):
        """Pace thresholds should be ordered"""
        assert PACE_SLOW_THRESHOLD < PACE_FAST_THRESHOLD
    
    def test_tension_thresholds_ordered(self):
        """Tension thresholds should be ordered"""
        assert TENSION_LOW_THRESHOLD < TENSION_OK_LOWER
        assert TENSION_OK_LOWER < TENSION_OK_UPPER
        assert TENSION_OK_UPPER < TENSION_HIGH_THRESHOLD
    
    def test_pace_thresholds_reasonable(self):
        """Pace thresholds should be in reasonable range"""
        assert 50 < PACE_SLOW_THRESHOLD < 150
        assert 100 < PACE_FAST_THRESHOLD < 200
    
    def test_tension_thresholds_in_bounds(self):
        """Tension thresholds should be in [0, 1]"""
        assert 0 <= TENSION_LOW_THRESHOLD <= 1
        assert 0 <= TENSION_OK_LOWER <= 1
        assert 0 <= TENSION_OK_UPPER <= 1
        assert 0 <= TENSION_HIGH_THRESHOLD <= 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
