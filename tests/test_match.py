from src import match


class TestNormalizeName:
    def test_last_first_reorder(self):
        assert match.normalize_name("WILLIAMSON, MARGARET ANN") == "MARGARET ANN WILLIAMSON"

    def test_suffix_and_punctuation_stripped(self):
        assert match.normalize_name("Robert Lee Tisdale, Jr.") == "ROBERT LEE TISDALE"

    def test_middle_initial_dropped(self):
        assert match.normalize_name("HARLAN J PRUETT") == "HARLAN PRUETT"

    def test_plain_first_last_untouched(self):
        assert match.normalize_name("Sarah Nguyen") == "SARAH NGUYEN"


class TestProbateCaption:
    def test_estate_wrapper(self):
        got = match.parse_probate_caption(
            "IN THE MATTER OF THE ESTATE OF MARGARET ANN WILLIAMSON, DECEASED"
        )
        assert got == "MARGARET ANN WILLIAMSON"

    def test_estate_wrapper_no_deceased(self):
        assert match.parse_probate_caption("In the Matter of the Estate of Bob Ray Smith") == "Bob Ray Smith"

    def test_in_re_form(self):
        assert match.parse_probate_caption("IN RE: TISDALE, ROBERT LEE") == "TISDALE, ROBERT LEE"

    def test_unrecognized_returns_input(self):
        assert match.parse_probate_caption("SOMETHING ELSE") == "SOMETHING ELSE"


class TestScoreMatch:
    def test_exact_after_normalization_is_high(self):
        s = match.score_match("WILLIAMSON, MARGARET ANN", "MARGARET WILLIAMSON")
        assert s >= match.CONFIDENT_THRESHOLD

    def test_spouse_joint_ownership_scores_reviewable(self):
        s = match.score_match("HARLAN J PRUETT", "PRUETT HARLAN & DANA")
        assert s >= match.FLOOR_THRESHOLD

    def test_unrelated_names_reject(self):
        s = match.score_match("HARLAN PRUETT", "JOHNSON MARTHA")
        assert s < match.FLOOR_THRESHOLD

    def test_empty_name_scores_zero(self):
        assert match.score_match("", "ANYONE") == 0.0

    def test_classify_bands(self):
        assert match.classify_confidence(0.95) == "confident"
        assert match.classify_confidence(0.70) == "needs_review"
        assert match.classify_confidence(0.10) == "reject"
