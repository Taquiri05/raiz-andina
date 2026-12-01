import base64
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import oidc_probe as oidc
import promover_raiz as deploy
import verificar_ci_cd as ci


class OIDCTests(unittest.TestCase):
    def test_subject_and_immutable_format(self):
        claims = {
            "iss": "https://token.actions.githubusercontent.com",
            "aud": "sts.amazonaws.com",
            "repository": oidc.REPO,
            "ref": oidc.REF,
            "repository_owner_id": "123",
            "repository_id": "456",
        }
        def token(subject, **extra):
            payload = base64.urlsafe_b64encode(json.dumps({**claims, "sub": subject, **extra}).encode())
            return f"header.{payload.decode().rstrip('=')}.signature"

        expected = "repo:Taquiri05/raiz-andina:ref:refs/heads/sprint3/despliegue"
        immutable = "repo:Taquiri05@123/raiz-andina@456:ref:refs/heads/sprint3/despliegue"
        self.assertEqual(oidc.subject(token(expected)), expected)
        self.assertEqual(oidc.subject(token(immutable)), immutable)
        for forged in (token(expected, ref="refs/heads/main"), token(expected, environment="production"),
                       token(expected, aud="another-audience")):
            with self.assertRaises(AssertionError):
                oidc.subject(forged)


class CIApprovalTests(unittest.TestCase):
    def test_exact_sha_and_successful_checks(self):
        sha = "a" * 40
        run = {"id": 42, "path": ".github/workflows/ci.yml", "event": "push", "head_sha": sha,
               "head_branch": "sprint3/despliegue", "head_repository": {"full_name": ci.REPO},
               "status": "completed", "conclusion": "success"}
        jobs = [{"name": "CI required checks", "status": "completed", "conclusion": "success"}]
        ci.validate_run(run, jobs, "42", False, sha)
        ci.validate_run({**run, "status": "in_progress", "conclusion": None}, jobs, "42", True, sha)
        for bad_run, bad_jobs, bad_sha in (
            (run, jobs, "b" * 40), ({**run, "event": "pull_request"}, jobs, sha),
            ({**run, "head_repository": {"full_name": "fork/raiz-andina"}}, jobs, sha),
            (run, [{**jobs[0], "conclusion": "failure"}], sha), (run, jobs * 2, sha),
        ):
            with self.assertRaises(ValueError):
                ci.validate_run(bad_run, bad_jobs, "42", False, bad_sha)


def resource(**updates):
    return {
        "ResourceChange": {
            "LogicalResourceId": "Web", "Action": "Modify", "Replacement": "False",
            "ResourceType": "AWS::ECS::Service", "Scope": ["Properties"],
            "Details": [{"Target": {"Attribute": "Properties", "Path": "/Properties/TaskDefinition"}}],
            **updates,
        }
    }


class PromotionTests(unittest.TestCase):
    def test_change_set_rejects_unexpected_properties_and_replacements(self):
        def validate(changes):
            deploy.validate_change_set({"ExecutionStatus": "AVAILABLE", "Changes": changes}, ["Web"])
        validate([resource()])
        for changes in (
            [resource(Action="Remove")],
            [resource(Replacement="Conditional")],
            [resource(LogicalResourceId="Database")],
            [resource(), resource()],
            [resource(Details=[{"Target": {"Attribute": "Properties", "Path": "/Properties/DesiredCount"}}])],
        ):
            with self.assertRaises(deploy.DeploymentError):
                validate(changes)

    def test_restore_skips_resources_changed_by_another_release(self):
        with patch.object(deploy, "stack_state", return_value=({}, {"another": True})), \
                patch.object(deploy, "apply_stack") as apply:
            with self.assertRaises(deploy.DeploymentError):
                deploy.restore_stack({}, {"desired": True}, "raiz-1-1")
            apply.assert_not_called()

    def test_pages_rollback_only_if_our_sha_is_current(self):
        pages = deploy.Pages.__new__(deploy.Pages)
        with patch.object(pages, "project", return_value={"canonical_deployment": {
            "id": "another", "deployment_trigger": {"metadata": {"commit_hash": "other-sha"}},
        }}), patch.object(pages, "query") as query:
            with self.assertRaises(deploy.DeploymentError):
                pages.restore("previous", "our-sha")
            query.assert_not_called()
        with patch.object(pages, "project", side_effect=[
            {"canonical_deployment": {"id": "ours", "deployment_trigger": {"metadata": {"commit_hash": "our-sha"}}}},
            {"canonical_deployment": {"id": "previous"}},
        ]), patch.object(pages, "query") as query:
            pages.restore("previous", "our-sha")
            query.assert_called_once_with("/deployments/previous/rollback", "POST")


if __name__ == "__main__":
    unittest.main()
