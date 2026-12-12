from contextlib import ExitStack
from datetime import datetime, timezone
from hashlib import sha256
import base64
import json
import os
import re
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".github" / "scripts"))
sys.path.insert(0, str(ROOT / "backend" / "scripts"))

import desplegar_aws as ecs
import diagnosticar_rq_ecs as rq
import migrar_aws as schema
import oidc_probe as oidc
import promover_backend_controlado as backend_release
import promover_frontend as frontend
import promover_raiz as deploy
import publicar_automatico as auto
import verificar_ci_cd as ci
import ventana_checkout as window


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
                "status": "completed", "conclusion": "success", "run_attempt": 1}
        jobs = [{"name": "CI required checks", "status": "completed", "conclusion": "success", "head_sha": sha}]
        ci.validate_run(run, jobs, "42", False, sha)
        ci.validate_run({**run, "status": "in_progress", "conclusion": None}, jobs, "42", True, sha)
        for bad_run, bad_jobs, bad_sha in (
            (run, jobs, "b" * 40), ({**run, "event": "pull_request"}, jobs, sha),
            ({**run, "run_attempt": 2}, jobs, sha),
            (run, [{**jobs[0], "head_sha": "b" * 40}], sha),
            ({**run, "head_repository": {"full_name": "fork/raiz-andina"}}, jobs, sha),
            (run, [{**jobs[0], "conclusion": "failure"}], sha), (run, jobs * 2, sha),
        ):
            with self.assertRaises(ValueError):
                ci.validate_run(bad_run, bad_jobs, "42", False, bad_sha)


    def test_failed_run_cannot_be_treated_as_an_active_success(self):
        sha = "a" * 40
        run = {"id": 42, "path": ".github/workflows/ci.yml", "event": "push", "head_sha": sha,
               "head_branch": "sprint3/despliegue", "head_repository": {"full_name": ci.REPO},
               "status": "completed", "conclusion": "failure", "run_attempt": 1}
        jobs = [{"name": "CI required checks", "status": "completed", "conclusion": "success", "head_sha": sha}]
        with self.assertRaises(ValueError):
            ci.validate_run(run, jobs, "42", True, sha)

    def test_obsolete_sha_is_rejected_before_a_second_release(self):
        env = {"GITHUB_SHA": "a" * 40, "GITHUB_REPOSITORY": ci.REPO, "GITHUB_REF": ci.REF,
               "GITHUB_EVENT_NAME": "push", "GITHUB_RUN_ATTEMPT": "1"}
        with patch.dict(os.environ, env), patch.object(ci, "gh", side_effect=[
            {"object": {"sha": "a" * 40}}, {"object": {"sha": "b" * 40}},
        ]):
            self.assertEqual(ci.verify_head(), "a" * 40)
            with self.assertRaisesRegex(ValueError, "punta"):
                ci.verify_head()

    def test_dispatch_requires_exact_sha_protected_branch_and_approved_push_ci(self):
        sha = "a" * 40
        env = {"GITHUB_SHA": sha, "GITHUB_REPOSITORY": ci.REPO, "GITHUB_REF": ci.REF,
               "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_RUN_ATTEMPT": "1",
               "GITHUB_RUN_ID": "77", "CI_RUN_ID": "42", "RAIZ_AUTHORIZED_RELEASE_SHA": sha,
               "GITHUB_REF_PROTECTED": "true",
               "GITHUB_WORKFLOW_REF": f"{ci.REPO}/.github/workflows/ci.yml@{ci.REF}"}
        with patch.dict(os.environ, env), patch.object(ci, "gh", return_value={"object": {"sha": sha}}):
            self.assertEqual(ci.verify_head(), sha)
            for change in ({"RAIZ_AUTHORIZED_RELEASE_SHA": "b" * 40}, {"GITHUB_REF_PROTECTED": "false"},
                           {"GITHUB_RUN_ATTEMPT": "2"}, {"GITHUB_WORKFLOW_REF": "otra-ruta"}):
                with self.subTest(change=change), patch.dict(os.environ, change), self.assertRaises(ValueError):
                    ci.verify_head()
        run = {"id": 42, "run_attempt": 1, "path": ".github/workflows/ci.yml", "event": "push", "head_sha": sha,
               "head_branch": "sprint3/despliegue", "head_repository": {"full_name": ci.REPO},
               "status": "completed", "conclusion": "success"}
        jobs = {"total_count": 1, "jobs": [{"name": "CI required checks", "status": "completed",
                                           "conclusion": "success", "head_sha": sha}]}
        for status in ("completed", "in_progress"):
            with self.subTest(status=status), patch.dict(os.environ, env), patch.object(sys, "argv", ["ci"]), \
                    patch.object(ci, "gh", side_effect=[{"object": {"sha": sha}}, {**run, "status": status}, jobs]):
                if status == "completed":
                    ci.main()
                else:
                    with self.assertRaises(ValueError):
                        ci.main()

    def test_production_workflow_keeps_active_run_and_only_one_caller(self):
        release = (ROOT / ".github/workflows/cd.yml").read_text(encoding="utf-8")
        workflow = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("group: raiz-andina-produccion\n  cancel-in-progress: false", release)
        self.assertIn("needs: ci-ok", workflow)
        self.assertIn("vars.RAIZ_CD_TARGET == github.sha", workflow)
        self.assertIn("vars.RAIZ_CD_ENABLED == 'true' &&", workflow)
        self.assertIn("vars.RAIZ_BACKEND_CD_TARGET == '' && vars.RAIZ_FRONTEND_CD_TARGET == ''", workflow)
        self.assertNotIn("uses: ./.github/workflows/cd-frontend.yml", workflow)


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
    def test_ecs_environment_order_does_not_hide_configuration_changes(self):
        entorno = [{"name": "FLASK_ENV", "value": "production"},
                   {"name": "CHATBOT_ENABLED", "value": "false"}]
        secrets = [{"name": "GROQ_API_KEY", "valueFrom": "ssm-reference"}]
        before = {"tags": [], "containerDefinitions": [{"image": "old", "environment": entorno,
                                                        "secrets": secrets}]}
        reordered = {"image": "candidate", "environment": entorno[::-1], "secrets": secrets}
        after = {"tags": [], "containerDefinitions": [reordered]}
        self.assertTrue(backend_release.same_task_with_image(before, after, "candidate"))
        self.assertEqual(reordered["environment"], entorno[::-1])
        for changes in (
            {"environment": [entorno[0], {"name": "CHATBOT_ENABLED", "value": "true"}]},
            {"environment": entorno + [entorno[1]]},
            {"secrets": [{"name": "GROQ_API_KEY", "valueFrom": "otra-referencia"}]},
            {"image": "distinta"},
        ):
            with self.subTest(changes=changes):
                self.assertFalse(backend_release.same_task_with_image(
                    before, {"tags": [], "containerDefinitions": [{**reordered, **changes}]}, "candidate"
                ))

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


    def test_pages_rollback_rejects_other_run_with_same_sha(self):
        pages = deploy.Pages.__new__(deploy.Pages)
        with patch.object(pages, "project", return_value={"canonical_deployment": {
            "id": "another", "deployment_trigger": {"metadata": {
                "commit_hash": "same-sha", "commit_message": "GitHub Actions 300",
            }},
        }}), patch.object(pages, "query") as query:
            with self.assertRaises(deploy.DeploymentError):
                pages.restore("previous", "same-sha", commit_message="GitHub Actions 299")
            query.assert_not_called()

    def test_frontend_smoke_failure_requests_rollback(self):
        pages = deploy.Pages.__new__(deploy.Pages)
        with patch.object(pages, "project", return_value={"canonical_deployment": {"id": "previous"}}), \
                patch.object(pages, "publish") as upload, patch.object(pages, "restore") as restore, \
                patch.object(frontend, "wait", side_effect=[
                    {"id": "new"}, deploy.DeploymentError("Falló la comprobación HTTPS"),
                ]):
            with self.assertRaises(deploy.DeploymentError):
                frontend.publish(pages, {"production_branch": "sprint3/despliegue"}, "previous",
                                 "sha", "GitHub Actions 299", lambda: False)
            upload.assert_called_once_with("sprint3/despliegue", "sha", commit_message="GitHub Actions 299")
            restore.assert_called_once_with("previous", "sha", commit_message="GitHub Actions 299")


class RqProbeTests(unittest.TestCase):
    def test_reuses_scheduler_network_without_enabling_exec(self):
        for allocation in ("ENABLED", "DISABLED"):
            network = {"awsvpcConfiguration": {
                "subnets": ["subnet-a", "subnet-b"], "securityGroups": ["sg-scheduler"],
                "assignPublicIp": allocation,
            }}
            scheduler = {"networkConfiguration": network, "platformVersion": "1.4.0"}
            probe = self.probe()
            with patch.object(rq, "service", return_value=scheduler), patch.object(
                rq, "aws", return_value={"tasks": [{"taskArn": "arn/task-id"}], "failures": []}
            ) as aws:
                probe.start()
            args = aws.call_args.args
            self.assertEqual(json.loads(args[args.index("--network-configuration") + 1]), network)
            self.assertEqual(args[args.index("--count") + 1], "1")
            self.assertEqual(args[args.index("--tags") + 1], "key=RaizDiagnostico,value=rq")
            self.assertIn("--disable-execute-command", args)
            self.assertEqual(args[args.index("--started-by") + 1], "raiz-rq-1-1-previa")
            self.assertEqual(args[args.index("--client-token") + 1], "raiz-rq-1-1-previa")

    def test_rejects_incomplete_or_published_network_and_mapped_ports(self):
        vpc = {"subnets": ["subnet-a"], "securityGroups": ["sg-scheduler"], "assignPublicIp": "ENABLED"}
        for network, service_properties in (
            ({}, {}),
            ({"awsvpcConfiguration": {**vpc, "securityGroups": []}}, {}),
            ({"awsvpcConfiguration": vpc}, {"loadBalancers": [{"targetGroupArn": "arn"}]}),
            ({"awsvpcConfiguration": vpc}, {"deployments": [{"serviceConnectConfiguration": {"enabled": True}}]}),
        ):
            scheduler = {"networkConfiguration": network, **service_properties}
            with patch.object(rq, "service", return_value=scheduler), patch.object(rq, "aws") as aws:
                with self.assertRaises(deploy.DeploymentError):
                    self.probe().start()
                aws.assert_not_called()
        with self.assertRaises(deploy.DeploymentError):
            self.probe(portMappings=[{"containerPort": 80}])

    def test_each_probe_stops_after_a_measurement_failure(self):
        pre = self.probe()
        post = self.probe("posterior")
        self.assertNotEqual(pre.run, post.run)
        for probe in (pre, post):
            with patch.object(probe, "start"), patch.object(probe, "stop") as stop, patch.object(
                probe, "samples", side_effect=deploy.DeploymentError("CloudWatch")
            ), patch.object(rq.time, "time", return_value=100):
                probe.deadline = 370
                with self.assertRaisesRegex(deploy.DeploymentError, "CloudWatch"):
                    probe.measure()
                stop.assert_called_once()

    def test_post_deployment_rejects_stale_or_inactive_rq_records(self):
        expected = {
            "scheduler_since": 100, "scheduler_birth_log": 105, "worker_since": 120, "worker_id": "new",
        }
        def sample(at, heartbeat, completed, worker_id="new", scheduler=105):
            return {"at": at, "schedulers": [scheduler], "workers": [
                [worker_id, 130, heartbeat, completed], ["old", 70, heartbeat, 100],
            ]}

        first = sample(150, 149, 5)
        current = sample(175, 174, 8)
        self.assertEqual(rq.successful_pair([first, current], **expected), (3, 25))
        for invalid in (
            sample(175, 174, 5),
            sample(175, 149, 8),
            sample(175, 174, 8, worker_id="another"),
            sample(175, 174, 8, scheduler=90),
            sample(175, 174, 8, scheduler=118),
            sample(175, 174, 8, scheduler=106),
        ):
            self.assertIsNone(rq.successful_pair([first, invalid], **expected))

    def test_expected_identities_come_from_the_exact_ecs_streams(self):
        tasks = {p: [{"taskArn": f"arn/{p}-task", "createdAt": f"1970-01-01T00:01:{s}+00:00"}]
                 for p, s in (("scheduler", 40), ("worker", 45))}
        templates = {p: {"containerDefinitions": [{
            "name": p,
            "logConfiguration": {"logDriver": "awslogs", "options": {
                "awslogs-group": f"/ecs/{p}", "awslogs-stream-prefix": "ecs",
            }},
        }]} for p in tasks}
        worker_id = "a" * 32
        with patch.object(rq, "aws", side_effect=[
            {"events": [{"timestamp": 110000, "message": "INFO rq_scheduler.scheduler Registering birth"}]},
            {"events": [{"message": f"Worker rq:worker:{worker_id} started with PID 1, version 2.1.0"}]},
        ]) as aws:
            self.assertEqual(rq.expected_identities(tasks, templates, 90), {
                "scheduler_since": 100, "scheduler_birth_log": 110, "worker_since": 105, "worker_id": worker_id,
            })
            self.assertIn("ecs/scheduler/scheduler-task", aws.call_args_list[0].args)
            self.assertIn("ecs/worker/worker-task", aws.call_args_list[1].args)
            with self.assertRaisesRegex(deploy.DeploymentError, "anterior"):
                rq.expected_identities(tasks, templates, 101)
            self.assertEqual(aws.call_count, 2)

    @staticmethod
    def probe(phase="previa", **container_properties):
        return rq.RqProbe("1-1", phase, "scheduler:4", {"containerDefinitions": [{
            "name": "scheduler",
            "logConfiguration": {"logDriver": "awslogs", "options": {
                "awslogs-group": "ecs-logs", "awslogs-stream-prefix": "ecs",
            }},
            **container_properties,
        }]})


class AutomaticReleaseTests(unittest.TestCase):
    def test_changes_use_each_deployed_sha(self):
        backend, frontend_sha, candidate = ("a" * 40, "b" * 40, "c" * 40)
        with patch.object(auto, "changed", side_effect=[True, False]) as changed:
            self.assertEqual(auto.changes(backend, frontend_sha, candidate), (True, False))
        self.assertEqual([c.args for c in changed.call_args_list], [
            (backend, candidate, auto.BACKEND_PATHS),
            (frontend_sha, candidate, auto.FRONTEND_PATHS),
        ])

    def test_only_exact_additive_schema_diff_is_admitted(self):
        version = (ROOT / auto.SCHEMA_REVISION_FILE).read_bytes()
        self.assertEqual(sha256(version.replace(b"\r\n", b"\n")).hexdigest(), auto.SCHEMA_FINGERPRINT)
        allowed = f"A\t{auto.SCHEMA_REVISION_FILE}\n".encode()
        for diff, content, accepted in (
            (allowed, version, True), (allowed + b"M\tbackend/migrations/env.py\n", version, False),
            (allowed, version + b"# cambio", False),
        ):
            with patch.object(auto, "changed", return_value=True), patch.object(
                auto, "command", side_effect=[Mock(stdout=diff), Mock(stdout=content)]
            ):
                if accepted:
                    self.assertTrue(auto.migration_change("old", "new"))
                else:
                    with self.assertRaisesRegex(ecs.DeploymentError, "esquema"):
                        auto.migration_change("old", "new")

    def test_rejects_old_checkout_frontend_before_ecs_promotion(self):
        with patch.object(auto, "git_check", side_effect=lambda *args: args[-1] != "pages-old"):
            with self.assertRaisesRegex(ecs.DeploymentError, "token"):
                auto.check_checkout_compatibility("old", "pages-old", "new", True, True)

    def test_historical_cut_requires_combined_release_and_exact_sha(self):
        sha = "a" * 40
        legacy = auto.HISTORICAL_PAGES
        env = {"RAIZ_CD_CHECKOUT_WINDOW_SHA": sha, "FRONTEND_AUTO": "true"}
        with patch.dict(os.environ, env), patch.object(auto, "git_check", side_effect=lambda *args: args[-1] == sha):
            self.assertTrue(auto.check_checkout_compatibility("old", legacy, sha, True, True))
            for arguments in (("old", legacy, sha, True, False), ("old", "unknown", sha, True, True)):
                with self.assertRaises(ecs.DeploymentError):
                    auto.check_checkout_compatibility(*arguments)
            with patch.dict(os.environ, {"RAIZ_CD_CHECKOUT_WINDOW_SHA": "other"}):
                with self.assertRaises(ecs.DeploymentError):
                    auto.check_checkout_compatibility("old", legacy, sha, True, True)
                self.assertTrue(auto.check_checkout_compatibility("old", legacy, sha, True, True, read_only=True))
        with patch.object(auto, "git_check", return_value=True):
            self.assertFalse(auto.check_checkout_compatibility(sha, sha, sha, True, True))

    def test_source_history_must_be_ancestral(self):
        with patch.object(auto, "git_check", return_value=False) as check:
            with self.assertRaisesRegex(ecs.DeploymentError, "antecesor"):
                auto.changed("a" * 40, "b" * 40, auto.BACKEND_PATHS)
            check.assert_called_once_with("merge-base", "--is-ancestor", "a" * 40, "b" * 40)

    def test_production_and_candidate_block_unprotected_branch(self):
        with patch.dict(os.environ, {"GITHUB_REF_PROTECTED": "false"}), patch.object(
            auto, "verify_ci"
        ), patch.object(auto, "verify_head", return_value="a" * 40), patch.object(
            auto, "rollout_id", return_value="123-1"
        ), patch.object(auto, "verify_session"), patch.object(auto, "frontend_state") as pages, patch.object(
            auto, "repository_uri"
        ) as ecr:
            for publish in (auto.publish, auto.publish_candidate):
                with self.assertRaisesRegex(ecs.DeploymentError, "protección"):
                    publish()
            pages.assert_not_called()
            ecr.assert_not_called()

    def test_chatbot_only_adds_three_web_entries_and_rejects_plaintext(self):
        arn = f"arn:aws:ssm:us-east-2:{auto.ACCOUNT}:parameter/raiz-andina/test-groq"
        original = {"containerDefinitions": [{"environment": [{"name": "OTRA", "value": "actual"}],
                                              "secrets": [{"name": "DB", "valueFrom": "ref-existente"}]}]}
        result = auto.chatbot_task(original, arn)["containerDefinitions"][0]
        self.assertEqual(result["environment"], original["containerDefinitions"][0]["environment"] + [
            {"name": "GROQ_MODEL", "value": "openai/gpt-oss-20b"},
            {"name": "CHATBOT_ENABLED", "value": "true"},
        ])
        self.assertEqual(result["secrets"], original["containerDefinitions"][0]["secrets"] + [
            {"name": "GROQ_API_KEY", "valueFrom": arn},
        ])
        original["containerDefinitions"][0]["environment"].append({"name": "GROQ_API_KEY", "value": "simulado"})
        with self.assertRaisesRegex(ecs.DeploymentError, "GROQ_API_KEY"):
            auto.chatbot_task(original, arn)

    def test_chatbot_reconciles_disabled_web_and_keeps_model_and_secret(self):
        arn = f"arn:aws:ssm:us-east-2:{auto.ACCOUNT}:parameter/raiz-andina/test-groq"
        task = {"containerDefinitions": [{
            "environment": [{"name": "CHATBOT_ENABLED", "value": "false"},
                            {"name": "GROQ_MODEL", "value": "openai/gpt-oss-20b"}],
            "secrets": [{"name": "GROQ_API_KEY", "valueFrom": arn}],
        }]}
        with patch.dict(os.environ, {"GROQ_SSM_PARAMETER_ARN": arn}):
            self.assertTrue(auto.chatbot_config_change(task, False, False))
            self.assertFalse(auto.chatbot_config_change(task, True, False))
            enabled = auto.chatbot_task(task, arn)
            self.assertFalse(auto.chatbot_config_change(enabled, False, False))
        self.assertEqual(enabled["containerDefinitions"][0]["secrets"], task["containerDefinitions"][0]["secrets"])
        self.assertEqual(task["containerDefinitions"][0]["environment"][0]["value"], "false")
        self.assertEqual(enabled["containerDefinitions"][0]["environment"][0]["value"], "true")

    def test_chatbot_uses_published_digest_only_for_web_and_rolls_back_on_failed_estado(self):
        arn = f"arn:aws:ssm:us-east-2:{auto.ACCOUNT}:parameter/raiz-andina/test-groq"
        image = "ecr@sha256:" + "a" * 64
        ref_prefix = f"arn:aws:ecs:us-east-2:{auto.ACCOUNT}:task-definition/raiz-andina-"
        old = {"Resources": {
            service: {"Type": "AWS::ECS::Service", "Properties": {"TaskDefinition": ref_prefix + process + ":1"}}
            for process, service in auto.SERVICES.items()
        }}
        new_ref = ref_prefix + "web:2"
        web = {"containerDefinitions": [{"image": image, "environment": []}], "tags": []}
        for fails in (False, True):
            with self.subTest(fails=fails), ExitStack() as mocks:
                mocks.enter_context(patch.dict(os.environ, {"GROQ_SSM_PARAMETER_ARN": arn}))
                mocks.enter_context(patch.object(auto, "verify_groq_parameter"))
                register = mocks.enter_context(patch.object(auto, "register", return_value=new_ref))
                mocks.enter_context(patch.object(auto, "task_template", return_value=auto.chatbot_task(web, arn)))
                mocks.enter_context(patch.object(auto, "stable_services"))
                mocks.enter_context(patch.object(auto, "running_tasks"))
                mocks.enter_context(patch.object(auto, "verify_runtime"))
                mocks.enter_context(patch.object(auto, "record"))
                migrations = mocks.enter_context(patch.object(auto, "run_migration"))
                pages = mocks.enter_context(patch.object(auto, "publish_frontend"))
                mocks.enter_context(patch.object(auto, "verify_chatbot_state", side_effect=(
                    ecs.DeploymentError("Estado no habilitado") if fails else None
                )))
                mocks.enter_context(patch.object(auto, "wait"))
                captured = {}

                def apply(stack, proposed, expected, name, before_execute):
                    self.assertEqual(expected, ["Web"])
                    refs = auto.revisions(proposed)
                    self.assertEqual(refs, {**auto.revisions(old), "web": new_ref})
                    captured["proposed"] = proposed
                    before_execute()

                mocks.enter_context(patch.object(auto, "apply_stack", side_effect=apply))
                mocks.enter_context(patch.object(auto, "stack_state", side_effect=lambda: (
                    {"StackStatus": "UPDATE_COMPLETE"}, captured["proposed"]
                )))
                rollback = mocks.enter_context(patch.object(auto, "restore_stack"))
                if fails:
                    with self.assertRaisesRegex(ecs.DeploymentError, "Estado no habilitado"):
                        auto.switch_chatbot({}, old, web, image, "123-1", Mock())
                    rollback.assert_called_once_with(old, captured["proposed"], "raiz-backend-123-1", expected=("Web",))
                else:
                    auto.switch_chatbot({}, old, web, image, "123-1", Mock())
                    rollback.assert_not_called()
                register.assert_called_once_with(auto.chatbot_task(web, arn), "web", image)
                migrations.assert_not_called()
                pages.assert_not_called()

    def test_compatible_migration_and_already_migrated_preflight(self):
        sha = "a" * 40
        guard = Mock()
        settings = {"RAIZ_CD_MIGRATION_SHA": sha}
        with patch.dict(os.environ, settings), patch.object(
            auto, "run_migration", side_effect=[auto.SCHEMA_BASE, auto.SCHEMA_HEAD, auto.SCHEMA_HEAD]
        ) as task:
            self.assertEqual(auto.resolve_schema("image", "123-1", sha, True, before_start=guard), auto.SCHEMA_HEAD)
            self.assertEqual(auto.resolve_schema("image", "124-1", sha, True, before_start=guard), auto.SCHEMA_HEAD)
        self.assertEqual([call.args[1] for call in task.call_args_list],
                         ["--verificar", "--aplicar-checkout", "--verificar"])

    def test_schema_writes_require_live_compatible_origin_and_exact_approval(self):
        for revision, diff, approval in (
            ("unknown", True, "ok"), (auto.SCHEMA_BASE, False, "ok"), (auto.SCHEMA_BASE, True, "other"),
        ):
            with self.subTest(revision=revision, diff=diff, approval=approval), patch.dict(
                os.environ, {"RAIZ_CD_MIGRATION_SHA": approval}
            ), patch.object(auto, "run_migration", return_value=revision) as task:
                with self.assertRaises(ecs.DeploymentError):
                    auto.resolve_schema("image", "123-1", "ok", diff, before_start=Mock())
                task.assert_called_once()

    def test_coordinated_release_simulates_success_and_safe_failure_order(self):
        old = {"Resources": {service: {"Properties": {"TaskDefinition": "old"}}
                             for service in auto.SERVICES.values()}}
        template = {"taskDefinitionArn": "arn/raiz-andina-web:5"}
        env = {"PROMOTE_BACKEND": "true", "PROMOTE_FRONTEND": "true", "GITHUB_REF_PROTECTED": "true",
               "FRONTEND_AUTO": "true", "BASELINE_DIGEST": "sha256:old",
               "PAGES_ID": "pages-old", "PAGES_SHA": "b" * 40, "CI_RUN_ID": "123", "GITHUB_RUN_ID": "456"}
        cases = ("success", "migration", "backend", "backend-health", "pages-not-published", "pages-restored",
                 "pages-unknown", "window-success", "window-restored", "window-unknown", "window-migration")
        for scenario in cases:
            with self.subTest(scenario=scenario), ExitStack() as mocks:
                events = []
                barrier = scenario.startswith("window-")
                fence = Mock()
                fence.close.side_effect = lambda: events.append("closed")
                fence.reopen.side_effect = lambda: events.append("reopened")
                mocks.enter_context(patch.object(auto, "CheckoutWindow", return_value=fence))
                artifact = mocks.enter_context(patch.object(auto, "check_artifact"))
                mocks.enter_context(patch.object(auto, "checkout_cors"))
                mocks.enter_context(patch.dict(os.environ, env))
                mocks.enter_context(patch.multiple(
                    auto, verify_ci=lambda: None, verify_head=lambda: "a" * 40, rollout_id=lambda: "123-1",
                    verify_session=lambda *_: None, changes=lambda *_: (True, True),
                    check_checkout_compatibility=lambda *_: barrier, migration_change=lambda *_: True,
                    frontend_state=lambda: (events.append("pages-proven") or ("pages-old", "b" * 40)),
                    repository_uri=lambda: "ecr",
                    backend_state=lambda _: ({}, old, {"web": template}, "ecr@sha256:old", "c" * 40),
                    stack_state=lambda: ({}, old), revisions=lambda _: {},
                    running_tasks=lambda *_: None,
                    verify_runtime=lambda: None, smoke_api=lambda: None,
                    chatbot_task=lambda task, _: task, verify_groq_parameter=lambda _: None,
                    verify_chatbot_state=lambda: None,
                    checked_image=lambda *_: "ecr@sha256:new", register=lambda *_: "arn/raiz-andina-web:6",
                    task_template=lambda *_: template, same_task_with_image=lambda *_: True,
                    record=lambda _: None,
                ))
                def migrate(*args, before_apply=None, **kwargs):
                    if before_apply:
                        before_apply()
                    events.append("migration")
                    if scenario in {"migration", "window-migration"}:
                        raise ecs.DeploymentError("Alembic no terminó")
                    return auto.SCHEMA_HEAD

                def switch(*args, before_switch=None):
                    if before_switch:
                        before_switch()
                    events.append("ecs")
                    if scenario == "backend":
                        raise ecs.DeploymentError("El backend falló")

                def pages(*, expected_previous, verify_previous):
                    if scenario == "pages-not-published":
                        raise ecs.DeploymentError("El artefacto no se publicó")
                    events.append("pages")
                    if scenario in {"pages-unknown", "window-unknown"}:
                        raise frontend.PagesRecoveryUnverified("Reversión no comprobada")
                    if scenario in {"pages-restored", "window-restored"}:
                        events.append("pages-restored")
                        self.assertTrue(verify_previous())
                        raise ecs.DeploymentError("Falló el smoke de Pages")
                    return "pages-new"

                def stable(*args):
                    if scenario == "backend-health" and "ecs" in events and "ecs-restored" not in events:
                        raise ecs.DeploymentError("El target no está saludable")

                mocks.enter_context(patch.object(auto, "stable_services", side_effect=stable))
                mocks.enter_context(patch.object(auto, "resolve_schema", side_effect=migrate))
                mocks.enter_context(patch.object(auto, "switch_backend", side_effect=switch))
                mocks.enter_context(patch.object(auto, "publish_frontend", side_effect=pages))
                mocks.enter_context(patch.object(auto, "recover", side_effect=lambda *_: events.append("ecs-restored")))
                if scenario in {"success", "window-success"}:
                    auto.publish()
                else:
                    with self.assertRaises(ecs.DeploymentError):
                        auto.publish()
                if barrier:
                    artifact.assert_called_once_with({"sha": "a" * 40, "run_id": "456"})
                operations = [e for e in events if e != "pages-proven"]
                self.assertEqual(operations, {
                    "success": ["migration", "ecs", "pages"],
                    "migration": ["migration"],
                    "backend": ["migration", "ecs"],
                    "backend-health": ["migration", "ecs", "ecs-restored"],
                    "pages-not-published": ["migration", "ecs", "ecs-restored"],
                    "pages-restored": ["migration", "ecs", "pages", "pages-restored", "ecs-restored"],
                    "pages-unknown": ["migration", "ecs", "pages"],
                    "window-success": ["closed", "migration", "ecs", "pages", "reopened"],
                    "window-restored": ["closed", "migration", "ecs", "pages", "pages-restored", "ecs-restored", "reopened"],
                    "window-unknown": ["closed", "migration", "ecs", "pages"],
                    "window-migration": ["closed", "migration"],
                }[scenario])
                if "ecs-restored" in events:
                    self.assertEqual(events[events.index("ecs-restored")-1], "pages-proven")


class CheckoutWindowTests(unittest.TestCase):
    def test_only_order_and_payment_creation_paths_match(self):
        def matches(path):
            return any(re.fullmatch(pattern, path) for pattern in window.PATHS)

        for path in ("/api/pedidos", "/api/takeaway", "/api/pedidos/123/pagos", "/api/pedidos%2F0%2Fpagos"):
            self.assertTrue(matches(path), path)
        for path in ("/api/webhooks/mercadopago", "/api/pedidos/estado/ABC", "/api/pedidos/3/pagos/instrucciones",
                     "/api/pedidos/3/cancelar-cliente", "/api/pedidos/3/estado"):
            self.assertFalse(matches(path), path)
        method = window.CheckoutWindow("42-1").conditions[0]
        self.assertEqual(method["HttpRequestMethodConfig"]["Values"], ["POST"])

    def test_checkout_preflight_accepts_only_the_expected_cors_headers(self):
        for allowed in (True, False):
            response = Mock(status=204)
            response.getheader.side_effect = lambda key: {
                "Access-Control-Allow-Origin": frontend.ORIGINS[0],
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, X-Seguimiento-Token" if allowed else "Content-Type",
            }.get(key)
            conn = Mock()
            conn.getresponse.return_value = response
            with patch.object(frontend, "ORIGINS", frontend.ORIGINS[:1]), patch.object(
                frontend, "HTTPSConnection", return_value=conn
            ):
                if allowed:
                    frontend.checkout_cors()
                else:
                    with self.assertRaises(ecs.DeploymentError):
                        frontend.checkout_cors()
            self.assertEqual(conn.request.call_args.args, ("OPTIONS", "/api/pedidos/0/pagos"))
            conn.close.assert_called_once()

    def test_priority_one_conflict_cannot_create_a_second_barrier(self):
        fence = window.CheckoutWindow("42-1")
        with patch.object(window, "service", return_value={"loadBalancers": [{"targetGroupArn": "target"}]}), \
                patch.object(window, "aws", side_effect=[
                    {"TargetGroups": [{"LoadBalancerArns": ["balancer"]}]},
                    {"LoadBalancers": [{"Type": "application", "Scheme": "internal"}]},
                    {"Listeners": [{"Port": 80, "Protocol": "HTTP", "ListenerArn": "listener"}]},
                    {"Rules": [{"Priority": "1", "Actions": [{"Type": "forward", "TargetGroupArn": "target"}]}]},
                ]) as api:
            with self.assertRaisesRegex(ecs.DeploymentError, "prioridad 1"):
                fence.close()
            self.assertEqual(api.call_count, 4)

    def test_rule_release_rejects_an_arn_from_a_different_execution(self):
        fence = window.CheckoutWindow("42-1")
        fence.arn = "ours"
        with patch.object(fence, "rules", return_value=[{"Priority": "1", "RuleArn": "other"}]), \
                patch.object(window, "aws") as aws:
            with self.assertRaises(ecs.DeploymentError):
                fence.reopen()
            aws.assert_not_called()


class MigrationSchemaTests(unittest.TestCase):
    def results(self, *, revision=schema.BASE, columns=None, indexes=None, bad_rows=False, lock=True):
        def query(sql):
            if "alembic_version" in sql:
                return Mock(scalars=lambda: Mock(all=lambda: [revision]))
            if "information_schema.COLUMNS" in sql:
                return Mock(all=lambda: columns or [])
            if "information_schema.STATISTICS" in sql:
                return Mock(all=lambda: indexes or [])
            if "information_schema.TABLES" in sql:
                return Mock(scalar_one=lambda: "InnoDB")
            if "EXISTS" in sql:
                return Mock(scalar_one=lambda: bad_rows)
            value = {"SELECT DATABASE()": "raiz_andina", "SELECT VERSION()": "8.4.0",
                     "SELECT @@SESSION.foreign_key_checks": 1}.get(sql, lock)
            return Mock(scalar_one=lambda: value, one=lambda: ("Ssl_cipher", "TLS simulada"))
        return Mock(side_effect=query)

    def test_readonly_preflight_validates_schema_and_releases_lock(self):
        query = self.results()
        upgrade = Mock()
        self.assertEqual(schema.transition(query, False, upgrade), schema.BASE)
        upgrade.assert_not_called()
        query.assert_called_with(f"SELECT RELEASE_LOCK('{schema.LOCK}')")

    def test_known_checkout_schema_requires_unique_full_index_and_consistent_rows(self):
        columns = [(name, "varchar", 64, "YES") for name in schema.COLUMNS]
        indexes = [(0, 1, "checkout_clave", None)]
        self.assertEqual(schema.schema(self.results(revision=schema.CHECKOUT, columns=columns, indexes=indexes)),
                         schema.CHECKOUT)
        for args in ({"revision": schema.BASE, "columns": columns}, {"revision": "unlisted"},
                     {"revision": schema.CHECKOUT, "columns": columns, "indexes": [(1, 1, "checkout_clave", None)]},
                     {"revision": schema.CHECKOUT, "columns": columns, "indexes": indexes, "bad_rows": True}):
            with self.subTest(args=args), self.assertRaises(RuntimeError):
                schema.schema(self.results(**args))

    def test_admitted_upgrade_verifies_both_revisions_on_the_same_lock(self):
        columns = [(name, "varchar", 64, "YES") for name in schema.COLUMNS]
        before = self.results()
        after = self.results(revision=schema.CHECKOUT, columns=columns,
                             indexes=[(0, 1, "checkout_clave", None)])
        upgrade = Mock()
        query = Mock(side_effect=lambda sql: (after if upgrade.called else before)(sql))
        self.assertEqual(schema.transition(query, True, upgrade), schema.CHECKOUT)
        upgrade.assert_called_once()
        query.assert_called_with(f"SELECT RELEASE_LOCK('{schema.LOCK}')")

    def test_recovery_point_must_be_available_encrypted_and_match_instance(self):
        host = "raiz.example.us-east-2.rds.amazonaws.com"
        snapshot = {"Status": "available", "SnapshotType": "manual", "Encrypted": True, "Engine": "mysql",
                    "EngineVersion": "8.4.1", "SnapshotCreateTime": datetime.now(timezone.utc).isoformat(),
                    "DBInstanceIdentifier": "demo", "DbiResourceId": "db-demo"}
        instance = {"DbiResourceId": "db-demo", "Endpoint": {"Address": host}, "DBInstanceStatus": "available"}
        with patch.dict(os.environ, {"RAIZ_CD_RDS_SNAPSHOT": "snapshot-ejemplo"}):
            for status, actual_host, accepted in (
                ("available", host, True), ("creating", host, False), ("available", "other", False),
            ):
                with patch.object(deploy, "aws", side_effect=[
                    {"DBSnapshots": [{**snapshot, "Status": status}]},
                    {"DBInstances": [{**instance, "Endpoint": {"Address": actual_host}}]},
                ]):
                    if accepted:
                        deploy.verify_recovery_point(host)
                    else:
                        with self.assertRaises(ecs.DeploymentError):
                            deploy.verify_recovery_point(host)

    def test_migration_run_task_uses_expected_network_and_tag_in_both_modes(self):
        env = {
            "AWS_ECS_MIGRATION_TASK_DEFINITION": "raiz-andina-migration:3",
            "AWS_ECS_MIGRATION_SUBNETS": "subnet-ab12, subnet-cd34",
            "AWS_ECS_MIGRATION_SECURITY_GROUPS": "sg-ab12",
        }
        definition = "raiz-andina-migration:4"
        task = {"containerDefinitions": [{
            "environment": [{"name": "RAIZ_AWS_RDS_HOST", "value": "test.us-east-2.rds.amazonaws.com"}],
            "logConfiguration": {"logDriver": "awslogs", "options": {
                "awslogs-region": deploy.REGION, "awslogs-group": "migration", "awslogs-stream-prefix": "ecs",
            }},
        }]}
        stopped = {"taskArn": "task", "taskDefinitionArn": definition, "lastStatus": "STOPPED",
                   "containers": [{"name": "migration", "exitCode": 0, "imageDigest": "sha256:abc"}]}
        for mode, phase in (("--verificar", "inspect"), ("--aplicar-checkout", "apply")):
            with self.subTest(mode=mode), patch.dict(os.environ, env), patch.object(
                deploy, "task_template", return_value=task
            ), patch.object(deploy, "register", return_value=definition), patch.object(
                deploy, "verify_recovery_point"
            ), patch.object(deploy, "aws", side_effect=[
                {"taskArns": []}, {"events": [{"message": f"RAIZ_SCHEMA {schema.CHECKOUT}"}]},
            ]), patch.object(ecs, "aws", side_effect=[
                {"tasks": [stopped], "failures": []}, {"tasks": [stopped]},
            ]) as aws:
                self.assertEqual(
                    deploy.run_migration("ecr@sha256:abc", mode, "1-1", before_start=Mock()), schema.CHECKOUT
                )
                args = aws.call_args_list[0].args
                self.assertEqual(args[:2], ("ecs", "run-task"))
                self.assertEqual(args[args.index("--tags") + 1], "key=RaizDiagnostico,value=alembic")
                self.assertEqual(args[args.index("--started-by") + 1], f"raiz-schema-1-1-{phase}")
                self.assertEqual(json.loads(args[args.index("--network-configuration") + 1]), {
                    "awsvpcConfiguration": {"assignPublicIp": "ENABLED", "subnets": ["subnet-ab12", "subnet-cd34"],
                                            "securityGroups": ["sg-ab12"]},
                })
                self.assertEqual(json.loads(args[args.index("--overrides") + 1])["containerOverrides"][0]["command"],
                                 ["python", "-m", "scripts.migrar_aws", mode])

    def test_migration_task_failure_is_detected_after_stopped(self):
        request = {"taskArn": "task", "taskDefinitionArn": "revision", "lastStatus": "STOPPED",
                   "containers": [{"name": "migration", "exitCode": 1, "imageDigest": "digest"}]}
        with patch.object(ecs, "aws", side_effect=[
            {"tasks": [request], "failures": []}, {"tasks": [request]}, {"tasks": [request]},
        ]) as aws:
            with self.assertRaisesRegex(ecs.DeploymentError, "salida exitosa"):
                ecs.migrate("cluster", "revision", {}, "--aplicar-checkout", "raiz-schema-1-1-apply", "digest")
            self.assertEqual([call.args[1] for call in aws.call_args_list],
                             ["run-task", "describe-tasks", "describe-tasks"])

    def test_schema_rejects_concurrency_and_releases_lock_after_failure(self):
        upgrade = Mock(side_effect=RuntimeError("migración fallida"))
        with self.assertRaisesRegex(RuntimeError, "bloqueo"):
            schema.transition(self.results(lock=False), True, upgrade)
        upgrade.assert_not_called()
        query = self.results()
        with self.assertRaisesRegex(RuntimeError, "migración fallida"):
            schema.transition(query, True, upgrade)
        query.assert_called_with(f"SELECT RELEASE_LOCK('{schema.LOCK}')")

    def test_ambiguous_pages_upload_does_not_confirm_rollback(self):
        pages = Mock()
        pages.project.return_value = {"canonical_deployment": {"id": "previous"}}
        pages.publish.side_effect = TimeoutError()
        confirm = Mock(return_value=True)
        with self.assertRaises(frontend.PagesRecoveryUnverified):
            frontend.publish(pages, {"production_branch": "prod"}, "previous", "sha", "run",
                             Mock(), verify_previous=confirm)
        pages.restore.assert_not_called()
        confirm.assert_not_called()


if __name__ == "__main__":
    unittest.main()
