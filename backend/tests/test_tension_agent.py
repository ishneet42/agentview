"""
Unit tests for Tension Agent
Tests the ProsodyLite tension scoring algorithm
"""
import pytest
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.tension_agent import (
    compute_tension_score,
    sigmoid,
    Features,
    TriggerMetrics,
    TARGET_PACE_WPM,
    WEIGHTS
)


class TestSigmoid:
    """Test sigmoid function"""
    
    def test_sigmoid_zero(self):
        """Sigmoid at 0 should be 0.5"""
        assert abs(sigmoid(0) - 0.5) < 0.001
    
    def test_sigmoid_positive(self):
        """Sigmoid of positive should be > 0.5"""
        assert sigmoid(3) > 0.5
    
    def test_sigmoid_negative(self):
        """Sigmoid of negative should be < 0.5"""
        assert sigmoid(-3) < 0.5
    
    def test_sigmoid_bounds(self):
        """Sigmoid should always be in [0, 1]"""
        for x in [-10, -5, 0, 5, 10]:
            result = sigmoid(x)
            assert 0 <= result <= 1


class TestTensionScoring:
    """Test tension score calculation"""
    
    def test_normal_speaking(self):
        """Test tension with normal speaking patterns"""
        features = Features(
            pace_wpm=130.0,  # Target pace
            pause_ratio=0.2,  # Normal pauses
            loudness_var=0.3,  # Moderate variation
            pitch_instability=0.3,  # Stable pitch
            created_at="2024-01-01T00:00:00"
        )
        triggers = TriggerMetrics(
            trigger_rate_per_min=5.0,  # Few fillers
            trigger_ratio=0.05,
            total_triggers=5,
            total_words=100,
            recent_triggers=[],
            created_at="2024-01-01T00:00:00"
        )
        
        result = compute_tension_score(features, triggers)
        
        # Normal speaking should have moderate tension (0.3-0.6)
        assert 0.2 <= result["tension"] <= 0.7
        assert "components" in result
        assert len(result["components"]) == 6
    
    def test_high_stress_speaking(self):
        """Test tension with high stress indicators"""
        features = Features(
            pace_wpm=180.0,  # Very fast
            pause_ratio=0.5,  # Many pauses
            loudness_var=0.8,  # Very inconsistent
            pitch_instability=0.9,  # Unstable
            created_at="2024-01-01T00:00:00"
        )
        triggers = TriggerMetrics(
            trigger_rate_per_min=25.0,  # Lots of fillers
            trigger_ratio=0.25,
            total_triggers=25,
            total_words=100,
            recent_triggers=[],
            created_at="2024-01-01T00:00:00"
        )
        
        result = compute_tension_score(features, triggers)
        
        # High stress should produce high tension (> 0.7)
        assert result["tension"] > 0.7
        assert result["tension"] <= 1.0
    
    def test_calm_speaking(self):
        """Test tension with calm speaking patterns"""
        features = Features(
            pace_wpm=130.0,  # Normal pace
            pause_ratio=0.1,  # Few pauses
            loudness_var=0.1,  # Consistent
            pitch_instability=0.1,  # Stable
            created_at="2024-01-01T00:00:00"
        )
        triggers = TriggerMetrics(
            trigger_rate_per_min=1.0,  # Very few fillers
            trigger_ratio=0.01,
            total_triggers=1,
            total_words=100,
            recent_triggers=[],
            created_at="2024-01-01T00:00:00"
        )
        
        result = compute_tension_score(features, triggers)
        
        # Calm should produce low tension (< 0.4)
        assert result["tension"] < 0.4
        assert result["tension"] >= 0.0
    
    def test_slow_pace_deviation(self):
        """Test that slow pace contributes to tension"""
        features = Features(
            pace_wpm=80.0,  # Very slow (50 below target)
            pause_ratio=0.1,
            loudness_var=0.1,
            pitch_instability=0.1,
            created_at="2024-01-01T00:00:00"
        )
        triggers = TriggerMetrics(
            trigger_rate_per_min=1.0,
            trigger_ratio=0.01,
            total_triggers=1,
            total_words=100,
            recent_triggers=[],
            created_at="2024-01-01T00:00:00"
        )
        
        result = compute_tension_score(features, triggers)
        
        # Slow pace should contribute to tension
        assert result["components"]["pace_deviation"] > 0.3
    
    def test_fast_pace_deviation(self):
        """Test that fast pace contributes to tension"""
        features = Features(
            pace_wpm=190.0,  # Very fast (60 above target)
            pause_ratio=0.1,
            loudness_var=0.1,
            pitch_instability=0.1,
            created_at="2024-01-01T00:00:00"
        )
        triggers = TriggerMetrics(
            trigger_rate_per_min=1.0,
            trigger_ratio=0.01,
            total_triggers=1,
            total_words=100,
            recent_triggers=[],
            created_at="2024-01-01T00:00:00"
        )
        
        result = compute_tension_score(features, triggers)
        
        # Fast pace should contribute to tension
        assert result["components"]["pace_deviation"] > 0.4
    
    def test_high_filler_rate(self):
        """Test that high filler rate increases tension"""
        features = Features(
            pace_wpm=130.0,
            pause_ratio=0.1,
            loudness_var=0.1,
            pitch_instability=0.1,
            created_at="2024-01-01T00:00:00"
        )
        triggers = TriggerMetrics(
            trigger_rate_per_min=30.0,  # Very high (capped at 20)
            trigger_ratio=0.3,
            total_triggers=30,
            total_words=100,
            recent_triggers=[],
            created_at="2024-01-01T00:00:00"
        )
        
        result = compute_tension_score(features, triggers)
        
        # Should be capped at 1.0
        assert result["components"]["trigger_rate"] == 1.0
    
    def test_component_weights_sum(self):
        """Test that component weights sum correctly"""
        total_weight = sum(WEIGHTS.values())
        assert abs(total_weight - 1.0) < 0.001  # Should sum to 1.0
    
    def test_tension_bounds(self):
        """Test that tension is always in [0, 1]"""
        # Test extreme values
        test_cases = [
            # (pace, pause, trigger_rate, loudness, pitch)
            (50, 0.0, 0, 0.0, 0.0),    # Minimum
            (250, 1.0, 50, 1.0, 1.0),  # Maximum
            (130, 0.5, 10, 0.5, 0.5),  # Middle
        ]
        
        for pace, pause, triggers_per_min, loud, pitch in test_cases:
            features = Features(
                pace_wpm=pace,
                pause_ratio=pause,
                loudness_var=loud,
                pitch_instability=pitch,
                created_at="2024-01-01T00:00:00"
            )
            trigger_metrics = TriggerMetrics(
                trigger_rate_per_min=triggers_per_min,
                trigger_ratio=triggers_per_min / 100,
                total_triggers=int(triggers_per_min),
                total_words=100,
                recent_triggers=[],
                created_at="2024-01-01T00:00:00"
            )
            
            result = compute_tension_score(features, trigger_metrics)
            assert 0 <= result["tension"] <= 1


class TestWeightedComponents:
    """Test individual component contributions"""
    
    def test_pace_weight(self):
        """Verify pace deviation has 30% weight"""
        assert WEIGHTS["pace_deviation"] == 0.30
    
    def test_pause_weight(self):
        """Verify pause ratio has 25% weight"""
        assert WEIGHTS["pause_ratio"] == 0.25
    
    def test_trigger_weight(self):
        """Verify trigger rate has 25% weight"""
        assert WEIGHTS["trigger_rate"] == 0.25
    
    def test_loudness_weight(self):
        """Verify loudness variance has 15% weight"""
        assert WEIGHTS["loudness_var"] == 0.15
    
    def test_pitch_weight(self):
        """Verify pitch instability has 5% weight"""
        assert WEIGHTS["pitch_instability"] == 0.05


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
