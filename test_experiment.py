import copy
import unittest
import experiment as lab


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.data = lab.fixtures()[0]["input"]
        self.good = lab.prepare(self.data, "after_results")

    def assertStatus(self, messages, expected, error=None):
        verdict = lab.check_structure(messages)
        self.assertEqual(verdict["status"], expected, verdict)
        if error:
            self.assertIn(error, verdict["errors"])

    def test_declared_summary_and_all_original_results(self):
        # Independent expected labels; never computed by prepare/check_structure.
        expected = {"separate_warning": (1, 4), "drop_warning": (5, 0), "after_results": (5, 4)}
        result = lab.run()
        for method, (valid, warning) in expected.items():
            with self.subTest(method=method):
                self.assertEqual(result["summary"][method], {
                    "designed_cases": 5, "warning_cases": 4, "local_structure_valid": valid,
                    "warnings_retained": warning, "results_preserved": 5})
        for case in result["cases"]:
            for method, row in case["methods"].items():
                self.assertTrue(row["results_preserved"])
                self.assertEqual(row["messages"][0], case["input"]["assistant"])
                expected_status = "invalid" if method == "separate_warning" and case["name"] != "no_warning" else "valid"
                self.assertEqual(row["local_structure"]["status"], expected_status)

    def test_no_warning_identical_all_placements(self):
        data = lab.fixtures()[-1]["input"]
        outputs = [lab.prepare(data, m) for m in lab.METHODS]
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[1], outputs[2])

    def test_error_and_parallel_twins(self):
        for fixture in lab.fixtures()[1:4]:
            with self.subTest(case=fixture["name"]):
                self.assertStatus(lab.prepare(fixture["input"], "after_results"), "valid")

    def test_wrong_missing_extra_duplicate_ids(self):
        for kind in ("wrong", "missing", "extra", "duplicate"):
            with self.subTest(kind=kind):
                m = copy.deepcopy(self.good)
                result = m[1]["content"][0]
                if kind == "wrong":
                    result["tool_use_id"] = "other"
                elif kind == "missing":
                    m[1]["content"].pop(0)
                else:
                    extra = copy.deepcopy(result)
                    if kind == "extra":
                        extra["tool_use_id"] = "other"
                    m[1]["content"].insert(0, extra)
                self.assertStatus(m, "invalid", "result_id_coverage_mismatch")

    def test_duplicate_call_id(self):
        m = copy.deepcopy(self.good)
        m[0]["content"].append(copy.deepcopy(m[0]["content"][0]))
        self.assertStatus(m, "invalid", "duplicate_call_id")

    def test_text_before_result(self):
        m = copy.deepcopy(self.good)
        m[1]["content"].reverse()
        self.assertStatus(m, "invalid", "text_before_result")

    def test_interposed_warning_and_disabled_check_negative_control(self):
        malformed = lab.prepare(self.data, "separate_warning")
        self.assertStatus(malformed, "invalid", "result_message_not_immediate")
        mutant = lab.check_structure(malformed, enforce_adjacency=False)
        # The deliberately disabled rule wrongly accepts this declared invalid fixture.
        self.assertEqual(mutant["status"], "valid")
        self.assertNotEqual(mutant["status"], "invalid")

    def test_hanging_call_and_unsolicited_result(self):
        self.assertStatus(self.good[:1], "invalid", "missing_results")
        self.assertStatus(self.good[1:], "invalid", "missing_call_group")

    def test_split_parallel_results(self):
        data = lab.fixtures()[2]["input"]
        m = [data["assistant"], {"role": "user", "content": [data["results"][0]]},
             {"role": "user", "content": [data["results"][1]]}]
        self.assertStatus(m, "invalid", "results_split_across_messages")

    def test_wrong_result_role(self):
        m = copy.deepcopy(self.good)
        m[1]["role"] = "assistant"
        self.assertStatus(m, "invalid", "result_not_in_user_message")

    def test_async_server_and_unknown_forms_unsupported(self):
        for kind in ("async", "server", "system", "nested", "unknown"):
            m = copy.deepcopy(self.good)
            if kind == "async":
                m[1]["content"][0]["status"] = "pending"
            elif kind == "server":
                m[0]["content"][0]["type"] = "server_tool_use"
            elif kind == "system":
                m[1]["role"] = "system"
            elif kind == "nested":
                m[1]["content"][0]["content"] = [{"type": "text", "text": "note"}]
            else:
                m[1]["content"][0]["new_field"] = True
            with self.subTest(kind=kind):
                self.assertStatus(m, "unsupported")

    def test_retention_is_exact_and_separate_from_structure(self):
        m = copy.deepcopy(self.good)
        m[1]["content"][-1]["text"] += " changed"
        observed = lab.inspect(self.data, m)
        self.assertEqual(observed["local_structure"]["status"], "valid")
        self.assertFalse(observed["warning_retained"])
        m[1]["content"][0]["content"] = lab.WARNING
        self.assertFalse(lab.inspect(self.data, m)["warning_retained"])

    def test_input_immutability_and_result_observer(self):
        original = copy.deepcopy(self.data)
        m = lab.prepare(self.data, "after_results")
        m[1]["content"][0]["content"] = "altered"
        self.assertEqual(self.data, original)
        self.assertFalse(lab.inspect(self.data, m)["results_preserved"])


if __name__ == "__main__":
    unittest.main()
