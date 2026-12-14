"""Tests for the feature-image model selection and compatibility preflight."""

import importlib.util
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


SCRIPT = Path(__file__).resolve().parents[1] / "generate-feature-image.py"
spec = importlib.util.spec_from_file_location("generate_feature_image", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class FeatureImageModelChecks(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "FEATURE_IMAGE_TEXT_MODELS": "gpt-6-luna,gpt-6.1-terra",
            "FEATURE_IMAGE_MODELS": "gpt-image-2.5-flare",
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    def client(self, text_ids=("gpt-6-luna", "gpt-6.1-terra")):
        client = Mock()
        ids = ("gpt-image-2.5-flare", *text_ids)
        client.models.list.return_value.data = [
            SimpleNamespace(id=model_id) for model_id in ids
        ]
        return client

    def test_default_text_models_are_current(self):
        with patch.dict(os.environ, {
            "FEATURE_IMAGE_TEXT_MODELS": "",
            "FEATURE_IMAGE_TEXT_MODEL": "",
        }):
            self.assertEqual(
                module.model_candidates("text"), ["gpt-6-luna", "gpt-6.1-terra"]
            )

    def test_preflight_probes_both_text_models_without_generating_images(self):
        client = self.client()
        with patch.object(module, "OpenAI", return_value=client):
            module.check_models()
        self.assertEqual(
            [call.kwargs["model"] for call in client.responses.create.call_args_list],
            ["gpt-6-luna", "gpt-6.1-terra"],
        )
        client.images.generate.assert_not_called()
        client.images.edit.assert_not_called()

    def test_deprecated_text_model_fails_even_if_still_in_catalog(self):
        client = self.client()
        client.responses.create.side_effect = [
            RuntimeError("The model has been deprecated"),
            SimpleNamespace(output_text="OK"),
        ]
        with patch.object(module, "OpenAI", return_value=client):
            with self.assertRaises(SystemExit) as caught:
                module.check_models()
        self.assertIn("gpt-6-luna", str(caught.exception))
        self.assertIn("deprecated", str(caught.exception))
        self.assertEqual(client.responses.create.call_count, 2)

    def test_deprecated_response_triggers_ordered_fallback(self):
        class DeprecatedModel(Exception):
            status_code = 404
            body = {}

        operation = Mock(side_effect=[
            DeprecatedModel("The model `gpt-6-luna` has been deprecated"),
            SimpleNamespace(output_text="Visual brief"),
        ])
        result = module.call_with_model_fallback(operation, "text", input="hello")
        self.assertEqual(result.output_text, "Visual brief")
        self.assertEqual(
            [call.kwargs["model"] for call in operation.call_args_list],
            ["gpt-6-luna", "gpt-6.1-terra"],
        )

    def test_missing_fallback_is_reported(self):
        client = self.client(text_ids=("gpt-6-luna",))
        with patch.object(module, "OpenAI", return_value=client):
            with self.assertRaises(SystemExit) as caught:
                module.check_models()
        self.assertIn("gpt-6.1-terra", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
