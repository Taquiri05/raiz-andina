import base64
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import diagnosticar_rq_ecs as rq
import oidc_probe as oidc
import promover_frontend as frontend
import promover_raiz as deploy
import publicar_automatico as auto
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
    def test_changes_use_each_deployed_sha_and_block_schema_changes(self):
        backend, frontend, candidate = ("a" * 40, "b" * 40, "c" * 40)
        with patch.object(auto, "changed", side_effect=[False, True, False]) as changed:
            self.assertEqual(auto.changes(backend, frontend, candidate), (True, False))
        self.assertEqual([c.args for c in changed.call_args_list], [
            (backend, candidate, ("backend/migrations",)),
            (backend, candidate, auto.BACKEND_PATHS),
            (frontend, candidate, auto.FRONTEND_PATHS),
        ])
        with patch.object(auto, "changed", return_value=True) as changed:
            with self.assertRaisesRegex(deploy.DeploymentError, "esquema"):
                auto.changes(backend, frontend, candidate)
            changed.assert_called_once()

    def test_source_history_must_be_ancestral(self):
        with patch.object(auto, "git_check", return_value=False) as check:
            with self.assertRaisesRegex(deploy.DeploymentError, "antecesor"):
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
            for run in (auto.publish, auto.publish_candidate):
                with self.assertRaisesRegex(deploy.DeploymentError, "protección"):
                    run()
            pages.assert_not_called()
            ecr.assert_not_called()

    def test_frontend_failure_after_backend_switch_triggers_backend_recovery(self):
        old = {"Resources": {p: {"Properties": {"TaskDefinition": "old"}} for p in auto.SERVICES.values()}}
        template = {"taskDefinitionArn": "arn/raiz-andina-web:5"}
        env = {"PROMOTE_BACKEND": "true", "PROMOTE_FRONTEND": "true", "GITHUB_REF_PROTECTED": "true",
               "BASELINE_DIGEST": "sha256:old", "PAGES_ID": "pages-old"}
        with patch.dict(os.environ, env), patch.multiple(
            auto, verify_ci=lambda: None, verify_head=lambda: "a" * 40, rollout_id=lambda: "123-1",
            verify_session=lambda *_: None, frontend_state=lambda: ("pages-old", "b" * 40),
            changed=lambda _, __, paths: paths != ("backend/migrations",),
            repository_uri=lambda: "ecr", backend_state=lambda _: ({}, old, {"web": template}, "ecr@sha256:old", "c" * 40),
            revisions=lambda _: {}, stable_services=lambda *args, **kwargs: None,
            checked_image=lambda *_: "ecr@sha256:new", register=lambda *_: "arn/raiz-andina-web:6",
            task_template=lambda *_: template, same_task_with_image=lambda *_: True, record=lambda _: None,
        ), patch.object(auto, "switch_backend") as switch, patch.object(auto, "publish_frontend",
            side_effect=deploy.DeploymentError("Pages")
        ), patch.object(auto, "recover") as recover:
            with self.assertRaisesRegex(deploy.DeploymentError, "Pages"):
                auto.publish()
            switch.assert_called_once()
            recover.assert_called_once_with(old, switch.call_args.args[3], "raiz-backend-123-1")


if __name__ == "__main__":
    unittest.main()
