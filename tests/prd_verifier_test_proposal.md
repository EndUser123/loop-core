# TASK-015 PRD-Verifier Test Proposal

## Overview

This document provides a comprehensive testing proposal for TASK-015 (prd-verifier skill implementation), including test cases, fixtures, and example verification reports.

## Test Fixtures Created

### Location
`/p/packages/loop-core/tests/fixtures/prd_verifier/`

### Fixture Categories

#### 1. Tiny Repository Scenarios

**`tiny_repo_complete`** - PASSING scenario
- Complete PRD with 11 requirements
- All tasks completed (11/11)
- Full implementation matching specs
- No user concerns
- Expected: Verification PASS

**`tiny_repo_incomplete`** - FAILING scenario
- Comprehensive PRD with 8 requirements
- Only 2 tasks completed (25%)
- Incomplete implementation
- User concerns present
- Expected: Verification FAIL

**`tiny_repo_no_prd`** - GRACEFUL scenario
- No PRD document
- Plan and implementation present
- Graceful handling required
- Expected: Verification PASS (assumes passing when no PRD)

#### 2. Chat Transcript Scenarios

**`transcript_with_concerns`**
- Contains 3 user concerns
- Includes blocker issue
- Should generate critical issues

**`transcript_clean`**
- Smooth development process
- No user concerns or blockers
- Should pass quality checks

#### 3. Configuration Scenarios

**`verification_config_enabled`**
- Full verification enabled
- All fields checked
- Standard thresholds (80%, 80%, 7/10)

**`verification_config_disabled`**
- Verification disabled
- For testing opt-out behavior

**`verification_config_custom_thresholds`**
- Custom thresholds (90%, 85%, 8/10)
- For testing threshold boundary conditions

#### 4. Example Verification Reports

**`example_report_pass`** - Complete passing report
**`example_report_fail`** - Complete failing report
**`example_report_partial`** - Partial passing report

## Test Case Proposals

### Priority 1: Core Functionality Tests

#### Test Suite: `TestPRDVerifierCore`

```python
class TestPRDVerifierCore:
    """Test core PRD verifier functionality."""

    def test_verification_pass_complete_implementation(self, tiny_repo_complete):
        """Test verification passes with complete implementation."""
        verifier = PRDVerifier(
            prd_path=str(tiny_repo_complete["prd"]),
            plan_path=str(tiny_repo_complete["plan"]),
            codebase_dir=str(tiny_repo_complete["code"]),
        )

        tasks = parse_plan_with_cache(tiny_repo_complete["plan"])
        loop_state = {
            "completion_indicators": 11,
            "metadata": {"transcript_path": None},
        }

        result = verifier.verify(tasks, loop_state)

        assert result.passed is True
        assert result.prd_coverage["coverage_percentage"] == 100.0
        assert result.spec_compliance["compliance_percentage"] == 100.0
        assert result.implementation_quality["code_quality_score"] == 10
        assert len(result.implementation_quality["critical_issues"]) == 0

    def test_verification_fail_incomplete_implementation(self, tiny_repo_incomplete):
        """Test verification fails with incomplete implementation."""
        verifier = PRDVerifier(
            prd_path=str(tiny_repo_incomplete["prd"]),
            plan_path=str(tiny_repo_incomplete["plan"]),
            codebase_dir=str(tiny_repo_incomplete["code"]),
        )

        tasks = parse_plan_with_cache(tiny_repo_incomplete["plan"])
        loop_state = {
            "completion_indicators": 2,
            "metadata": {"transcript_path": None},
        }

        result = verifier.verify(tasks, loop_state)

        assert result.passed is False
        assert result.prd_coverage["coverage_percentage"] < 80.0
        assert "JWT" in str(result.prd_coverage["missing_requirements"])

    def test_verification_graceful_no_prd(self, tiny_repo_no_prd):
        """Test verification handles missing PRD gracefully."""
        verifier = PRDVerifier(
            prd_path=None,
            plan_path=str(tiny_repo_no_prd["plan"]),
        )

        tasks = parse_plan_with_cache(tiny_repo_no_prd["plan"])
        result = verifier.verify(tasks, {})

        # Should pass when no PRD
        assert result.passed is True
        assert "No PRD file provided" in result.spec_compliance["details"]
```

### Priority 2: Integration Tests

#### Test Suite: `TestPRDVerifierIntegration`

```python
class TestPRDVerifierIntegration:
    """Test PRD verifier integration with loop system."""

    def test_verification_updates_loop_state(self, tiny_repo_complete):
        """Test verification result updates loop_state correctly."""
        verifier = PRDVerifier(
            prd_path=str(tiny_repo_complete["prd"]),
            plan_path=str(tiny_repo_complete["plan"]),
        )

        tasks = parse_plan_with_cache(tiny_repo_complete["plan"])
        loop_state = {
            "current_task_id": "TASK-011",
            "completion_indicators": 11,
            "metadata": {},
        }

        result = verifier.verify(tasks, loop_state)

        # Update loop state with verification result
        loop_state["verification_status"] = {
            "passed": result.passed,
            "report_path": result.report_path,
            "timestamp": result.timestamp,
        }

        assert loop_state["verification_status"]["passed"] is True
        assert loop_state["verification_status"]["report_path"]
        assert loop_state["verification_status"]["timestamp"]

    def test_verification_report_persistence(self, tiny_repo_complete, tmp_path):
        """Test verification report persists across iterations."""
        report_path = tmp_path / ".claude" / "loop" / "verification-report.md"

        verifier = PRDVerifier(
            prd_path=str(tiny_repo_complete["prd"]),
            plan_path=str(tiny_repo_complete["plan"]),
            config_path=str(tmp_path / "config.yaml"),
        )

        # Create config with custom report path
        config = {
            "verification": {
                "enabled": True,
                "write_report": str(report_path),
            }
        }
        # Write config...

        tasks = parse_plan_with_cache(tiny_repo_complete["plan"])
        result = verifier.verify(tasks, {})

        # Verify report persists
        assert report_path.exists()
        report_content = report_path.read_text()
        assert "# Verification Report" in report_content
        assert "PASS" in report_content

    def test_verification_with_user_concerns(self, tiny_repo_incomplete, transcript_with_concerns):
        """Test verification detects and handles user concerns."""
        verifier = PRDVerifier(
            prd_path=str(tiny_repo_incomplete["prd"]),
            plan_path=str(tiny_repo_incomplete["plan"]),
        )

        tasks = parse_plan_with_cache(tiny_repo_incomplete["plan"])
        loop_state = {
            "completion_indicators": 2,
            "metadata": {
                "transcript_path": str(transcript_with_concerns),
            },
        }

        result = verifier.verify(tasks, loop_state)

        # Should detect user concerns
        assert len(result.implementation_quality["critical_issues"]) > 0
        assert any("OAuth" in issue for issue in result.implementation_quality["critical_issues"])
        assert result.implementation_quality["code_quality_score"] < 7
```

### Priority 3: Edge Case Tests

#### Test Suite: `TestPRDVerifierEdgeCases`

```python
class TestPRDVerifierEdgeCases:
    """Test PRD verifier edge cases."""

    def test_verification_with_malformed_prd(self, tmp_path):
        """Test verification handles malformed PRD gracefully."""
        malformed_prd = tmp_path / "prd.md"
        malformed_prd.write_text("This is not a valid PRD {{{")

        plan = tmp_path / "plan.md"
        plan.write_text("# Plan\n- [x] TASK-001: Do something")

        verifier = PRDVerifier(prd_path=str(malformed_prd), plan_path=str(plan))
        tasks = parse_plan_with_cache(plan)

        # Should handle gracefully
        result = verifier.verify(tasks, {})
        assert isinstance(result, VerificationResult)

    def test_verification_with_empty_plan(self, tmp_path):
        """Test verification handles empty plan gracefully."""
        empty_plan = tmp_path / "plan.md"
        empty_plan.write_text("# Empty Plan\n")

        verifier = PRDVerifier(plan_path=str(empty_plan))
        tasks = parse_plan_with_cache(empty_plan)

        result = verifier.verify(tasks, {})
        assert isinstance(result, VerificationResult)

    def test_verification_threshold_boundary_conditions(self, tmp_path):
        """Test verification at exact threshold boundaries."""
        # Test 79.9% (should fail)
        # Test 80.0% (should pass)
        # Test 80.1% (should pass)

        plan = tmp_path / "plan.md"
        prd = tmp_path / "prd.md"

        # Create scenarios for each boundary
        for coverage in [79.9, 80.0, 80.1]:
            # Setup test with specific coverage
            # Verify expected behavior
            pass

    @pytest.mark.parametrize("quality_score,expected_pass", [
        (6, False),
        (7, True),
        (8, True),
        (9, True),
        (10, True),
    ])
    def test_quality_score_thresholds(self, quality_score, expected_pass):
        """Test implementation quality score thresholds."""
        # Parametrized test for score thresholds
        pass
```

### Priority 4: Multi-Terminal Tests

#### Test Suite: `TestPRDVerifierMultiTerminal`

```python
class TestPRDVerifierMultiTerminal:
    """Test PRD verifier multi-terminal isolation."""

    def test_verification_isolated_per_terminal(self, tmp_path):
        """Test verification state is isolated per terminal."""
        # Create two terminals with different PRDs
        terminal1_repo = tiny_repo_complete(tmp_path / "term1")
        terminal2_repo = tiny_repo_incomplete(tmp_path / "term2")

        # Run verification in terminal 1
        verifier1 = PRDVerifier(
            prd_path=str(terminal1_repo["prd"]),
            plan_path=str(terminal1_repo["plan"]),
        )
        result1 = verifier1.verify([], {})

        # Run verification in terminal 2
        verifier2 = PRDVerifier(
            prd_path=str(terminal2_repo["prd"]),
            plan_path=str(terminal2_repo["plan"]),
        )
        result2 = verifier2.verify([], {})

        # Verify isolation
        assert result1.passed is True
        assert result2.passed is False

    def test_verification_report_per_terminal(self, tmp_path):
        """Test verification reports are terminal-specific."""
        # Create terminals with different report paths
        # Verify reports don't interfere
        pass
```

## Existing Verification Patterns Research

### Pattern 1: Three-Tier Verification Structure

**Source**: `skills/prd-verifier/verifier.py`

**Pattern**:
```python
def verify(tasks, loop_state):
    # Tier 1: PRD Coverage
    prd_coverage = _verify_prd_coverage(tasks)

    # Tier 2: Spec Compliance
    spec_compliance = _verify_spec_compliance(tasks)

    # Tier 3: Implementation Quality
    impl_quality = _verify_implementation_quality(tasks, loop_state)

    # Determine overall pass
    passed = _determine_pass_status(result, fields)

    return VerificationResult(...)
```

**Reusability**: Excellent pattern for other verification scenarios

### Pattern 2: Claim Detection → Evidence → Verdict

**Source**: `.claude/hooks/anti_sycophancy/hypothesis_as_fact_detector.py`

**Pattern**:
```python
# 1. Detect claims
claims = detect_claims(response_text)

# 2. Gather evidence
evidence = gather_tool_evidence(claims, tool_events)

# 3. Render verdict
for claim in claims:
    verdict = match_claim_to_evidence(claim, evidence)
    # SUPPORTED, REFUTED, or SILENT
```

**Reusability**: Can be adapted for PRD requirement verification

### Pattern 3: Verification Result Dataclass

**Source**: `skills/prd-verifier/verifier.py`

**Pattern**:
```python
@dataclass
class VerificationResult:
    passed: bool
    report_path: str
    timestamp: str
    prd_coverage: dict[str, Any] = field(default_factory=dict)
    spec_compliance: dict[str, Any] = field(default_factory=dict)
    implementation_quality: dict[str, Any] = field(default_factory=dict)
    summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        # JSON serialization
```

**Reusability**: Standard result structure for all verification types

### Pattern 4: Threshold-Based Decision Logic

**Source**: `skills/prd-verifier/verifier.py:_determine_pass_status`

**Pattern**:
```python
def _determine_pass_status(result, fields):
    for field in fields:
        if field == "prd_coverage":
            if result.prd_coverage["coverage_percentage"] < 80.0:
                return False
        elif field == "implementation_quality":
            if result.implementation_quality["code_quality_score"] < 7:
                return False
            if result.implementation_quality["critical_issues"]:
                return False
    return True
```

**Reusability**: Configurable threshold pattern

## Verification Report Contract (TASK-007)

### Input Contract

```python
def verify(
    prd_path: str | None = None,           # Path to PRD document
    plan_path: str | None = None,          # Path to plan file
    codebase_dir: str | None = None,       # Path to codebase
    tasks: list[dict[str, Any]] = None,    # Parsed task list
    loop_state: dict[str, Any] = None,    # Loop state
) -> VerificationResult:
    """
    Returns:
        VerificationResult with:
        - passed: bool
        - report_path: str
        - timestamp: str
        - prd_coverage: dict
        - spec_compliance: dict
        - implementation_quality: dict
        - summary: str
    """
```

### Output Contract

**VerificationResult Fields**:
- `passed`: Overall pass/fail boolean
- `report_path`: Path to generated markdown report
- `timestamp`: ISO 8601 timestamp
- `prd_coverage`: Requirements coverage metrics
- `spec_compliance`: Technical spec compliance
- `implementation_quality`: Code quality + user concerns
- `summary`: Human-readable summary

**Pass Thresholds**:
- PRD Coverage: ≥80.0%
- Spec Compliance: ≥80.0%
- Implementation Quality: ≥7/10 AND no critical issues

### State Update Contract

```python
# Update loop_state with verification result
loop_state["verification_status"] = {
    "passed": result.passed,
    "report_path": result.report_path,
    "timestamp": result.timestamp,
    "prd_coverage": result.prd_coverage,
    "spec_compliance": result.spec_compliance,
    "implementation_quality": result.implementation_quality,
}
```

## Test Execution Plan

### Phase 1: Fix Existing Tests (Immediate)
1. Fix import error in `test_prd_verifier.py` line 20
2. Add `__init__.py` to `skills/prd-verifier/`
3. Verify existing tests run successfully

### Phase 2: Add Fixtures (Current)
1. ✅ Create fixtures directory structure
2. ✅ Implement tiny repository scenarios
3. ✅ Create transcript fixtures
4. ✅ Add configuration fixtures
5. ✅ Generate example reports

### Phase 3: Implement Test Cases (Next)
1. Core functionality tests (Priority 1)
2. Integration tests (Priority 2)
3. Edge case tests (Priority 3)
4. Multi-terminal tests (Priority 4)

### Phase 4: Coverage & Documentation (Final)
1. Achieve >80% test coverage
2. Document test scenarios
3. Create test execution guide

## Acceptance Criteria Verification

### TASK-015 Requirements:
- ✅ Tests simulate tiny repo with PRD/plan
- ✅ Show verification report produced
- ⏳ Flag set correctly in loop_state

### Missing Items:
1. Fix import paths for test execution
2. Add SKILL.md for prd-verifier skill
3. Integrate with run_verification() function
4. Add verification_passed flag setting

## Recommendations for Policy Specialist

### Immediate Actions:
1. **Use fixtures** from `/p/packages/loop-core/tests/fixtures/prd_verifier/fixtures.py`
2. **Reference example reports** for expected output format
3. **Follow verification patterns** from existing hooks infrastructure
4. **Implement SKILL.md** using verification contract specification

### Testing Strategy:
1. Start with `tiny_repo_complete` (passing scenario)
2. Add `tiny_repo_incomplete` (failing scenario)
3. Test graceful handling with `tiny_repo_no_prd`
4. Verify multi-terminal isolation

### Success Metrics:
- All fixtures produce valid verification results
- Reports match expected format
- Loop state updates correctly
- Multi-terminal isolation verified
