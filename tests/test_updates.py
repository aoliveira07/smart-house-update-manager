import pytest
from conftest import add_update, pump


@pytest.mark.parametrize("category", ["CORE", "APP", "HACS_SOFTWARE"])
async def test_individual_update_success(env, category):
    add_update(env, category)
    await env.m.start()
    await pump(env)
    run = env.state.history()[0]
    assert run["status"] == "success"
    assert [u["category"] for u in run["updates_completed"]] == [category]


async def test_hacs_install_uses_bounded_ack_timeout(env):
    add_update(env, "HACS_SOFTWARE")
    await env.m.start()
    await pump(env)
    assert env.ha.install_timeouts == [60]
    assert env.ha.marketplace_bridge_configured


async def test_run_history_does_not_persist_admin_token(env):
    env.m.config["admin_token"] = "admin-secret"
    await env.m.start()
    assert env.state.active()["options"]["admin_token"] == ""


async def test_hacs_downloaded_target_waiting_for_restart_is_success(env):
    add_update(env, "HACS_SOFTWARE")
    env.ha.stage_hacs = True
    await env.m.start()
    await pump(env)
    run = env.state.history()[0]
    assert run["status"] == "success"
    assert run["updates_completed"][0]["target"] == "2"
    assert len(env.ha.install_timeouts) == 1


async def test_hacs_uncertain_timeout_reconciles_staged_target_without_retry(env):
    add_update(env, "HACS_SOFTWARE")
    env.ha.stage_hacs = True
    env.ha.hacs_uncertain = True
    await env.m.start()
    await pump(env, 12)
    run = env.state.history()[0]
    assert run["status"] == "success"
    assert len(env.ha.install_timeouts) == 1
    assert any(event["phase"] == "RECOVERY" for event in env.state.events())


async def test_hacs_uncertain_response_retries_only_after_no_active_work_is_proven(env):
    add_update(env, "HACS_SOFTWARE")
    env.ha.entities[0]["attributes"]["in_progress"] = False
    env.ha.hacs_uncertain_without_mutation = True
    env.m.config["recovery"]["retry_interval_minutes"] = 0
    await env.m.start()
    await pump(env, 20)
    run = env.state.history()[0]
    assert run["status"] == "success"
    assert len(env.ha.install_timeouts) == 2
    assert any("nova tentativa segura" in event["message"] for event in env.state.events())


async def test_hacs_safe_retry_honors_recovery_interval(env):
    add_update(env, "HACS_SOFTWARE")
    env.ha.entities[0]["attributes"]["in_progress"] = False
    env.ha.hacs_uncertain_without_mutation = True
    env.m.config["recovery"]["retry_interval_minutes"] = 5
    await env.m.start()
    await pump(env, 20)
    assert len(env.ha.install_timeouts) == 1
    assert env.state.active()["status"] == "blocked"
    assert env.state.active()["recovery"]["retry_pending"] is True

    env.now[0] += 301
    await pump(env, 20)
    assert len(env.ha.install_timeouts) == 2
    assert env.state.history()[0]["status"] == "success"


async def test_hacs_marketplace_warning_defers_without_retry(env):
    add_update(env, "HACS_SOFTWARE")
    env.ha.marketplace_warning_accepted = False
    await env.m.start()
    await pump(env, 20)
    run = env.state.history()[0]
    assert run["status"] == "deferred"
    assert env.state.active() is None
    assert len(env.ha.install_timeouts) == 1
    assert env.ha.marketplace_bridge_configured
    assert run["hacs_blocker"]["type"] == "marketplace_warning"
    assert "Marketplace" in run["deferred_reason"]
    assert run["hacs_blocker"]["user_name"] == "Supervisor"


async def test_hacs_marketplace_warning_does_not_block_other_updates(env):
    add_update(env, "HACS_SOFTWARE")
    add_update(env, "CORE")
    env.ha.marketplace_warning_accepted = False
    await env.m.start()
    await pump(env, 30)
    run = env.state.history()[0]
    assert run["status"] == "deferred"
    assert [u["category"] for u in run["updates_completed"]] == ["CORE"]
    assert [u["category"] for u in run["updates_deferred"]] == ["HACS_SOFTWARE"]
    assert len(env.ha.install_timeouts) == 1
    assert env.ha.marketplace_bridge_configured
    assert len(env.sup.posts("/core/update")) == 1
    assert env.state.active() is None


async def test_hacs_uncertain_response_without_idle_flag_fails_closed(env):
    add_update(env, "HACS_SOFTWARE")
    env.ha.hacs_uncertain_without_mutation = True
    env.m.config["recovery"]["retry_interval_minutes"] = 0
    await env.m.start()
    await pump(env, 20)
    run = env.state.history()[0]
    assert run["status"] == "failed"
    assert len(env.ha.install_timeouts) == 1


@pytest.mark.parametrize("category,path", [("CORE", "/core/update"), ("APP", "/store/addons/test_app/update"), ("OS", "/os/update")])
async def test_update_failure(env, category, path):
    add_update(env, category)
    env.sup.fail.add(path)
    await env.m.start()
    await pump(env)
    run = env.state.history()[0]
    assert run["status"] == "failed"
    assert not run["os_reboot_required"]
    assert len(env.sup.posts(path)) == 1


async def test_os_staged_without_immediate_reboot(env):
    add_update(env, "OS")
    await env.m.start()
    await pump(env)
    assert env.state.active()["status"] == "waiting_reboot"
    assert env.state.active()["os_reboot_required"]
    assert not env.sup.posts("/host/reboot")


async def test_order_and_complete_plan(env):
    for category in ["OS", "CORE", "HACS_SOFTWARE", "APP"]:
        add_update(env, category)
    await env.m.start()
    await pump(env)
    assert [u["category"] for u in env.state.active()["queue"]] == ["APP", "HACS_SOFTWARE", "CORE", "OS"]
    assert [c[1] for c in env.sup.posts()] == ["/backups/new/full", "/store/addons/test_app/update", "/core/update", "/os/update"]


@pytest.mark.parametrize("enabled", [True, False])
async def test_supervisor_native_auto_update(env, enabled):
    env.sup.supervisor["auto_update"] = enabled
    await env.m.start()
    await pump(env)
    assert len(env.sup.posts("/supervisor/options")) == (0 if enabled else 1)
    assert not env.sup.posts("/supervisor/update")


async def test_native_auto_update_opt_out(env):
    env.sup.supervisor["auto_update"] = False
    env.m.config["supervisor"]["ensure_native_auto_update"] = False
    await env.m.start()
    await pump(env)
    assert not env.sup.posts()
