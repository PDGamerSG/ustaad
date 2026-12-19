from test_api import client, sign_in  # noqa: F401

JOB = {"variant_id": "kiger-10t", "outcome": "fixed", "minutes": 20}


def add(client, workshop="ws-tn-2", **body):  # noqa: F811
    return client.post("/workshop/mechanics", json=body, headers=sign_in(client, workshop))


def close(client, mechanic, fault, workshop="ws-tn-2", **change):  # noqa: F811
    job = {**JOB, "fault_id": fault, "mechanic_id": mechanic, **change}
    return client.post("/cases", json=job, headers=sign_in(client, workshop)).json()


def test_a_record_grows_with_confirmed_repairs(client):  # noqa: F811
    person = add(client, name="  Selvi   R ").json()
    assert person["name"] == "Selvi R"
    close(client, person["id"], "boost_hose_leak")
    close(client, person["id"], "boost_hose_leak")
    close(client, person["id"], "turbo_seal_worn", outcome="not_fixed")
    r = client.get(f"/skills/{person['link']}", params={"lang": "ta"}).json()
    assert (r["jobs"], r["fixed"], r["high_voltage_fixed"]) == (3, 2, 0)
    [turbo] = r["systems"]
    assert (turbo["system"], turbo["fixed"]) == ("Turbo", 2)
    assert [f["name"] for f in turbo["done"]] == ["டர்போ ஹோஸில் கசிவு"]
    assert {f["id"] for f in turbo["open"]} == {"wastegate_stuck", "turbo_seal_worn"}


def test_the_workshop_sees_names_and_not_the_record(client):  # noqa: F811
    person = add(client, name="Arjun").json()
    listed = client.get("/workshop/mechanics", headers=sign_in(client, "ws-tn-2")).json()
    assert listed == [{"id": person["id"], "name": "Arjun"}]
    assert client.get(f"/skills/{person['id']}").status_code == 404
    assert client.get("/workshop/mechanics").status_code == 401
    assert client.get("/workshop/mechanics", headers=sign_in(client, "ws-mh-1")).json() == []


def test_the_record_moves_with_the_person(client):  # noqa: F811
    person = add(client, name="Meera").json()
    close(client, person["id"], "boost_hose_leak")
    joined = add(client, "ws-mh-1", link=person["link"]).json()
    assert joined == {"id": person["id"], "name": "Meera", "link": None}
    leave = f"/workshop/mechanics/{person['id']}/remove"
    assert client.post(leave, headers=sign_in(client, "ws-tn-2")).status_code == 200
    assert client.post(leave, headers=sign_in(client, "ws-tn-2")).status_code == 404
    close(client, person["id"], "wastegate_stuck", "ws-mh-1")
    r = client.get(f"/skills/{person['link']}").json()
    assert r["fixed"] == 2
    assert r["workshops"] == ["Madurai Mobile 1", "Pune West"]


def test_a_job_is_kept_when_the_person_is_not_known_there(client):  # noqa: F811
    person = add(client, name="Ravi").json()
    saved = close(client, person["id"], "boost_hose_leak", "ws-mh-1")
    assert saved["fixed_before"] == 1
    assert client.get(f"/skills/{person['link']}").json()["jobs"] == 0


def test_a_person_can_delete_the_record(client):  # noqa: F811
    person = add(client, name="Kavya").json()
    saved = close(client, person["id"], "boost_hose_leak")
    assert client.post(f"/skills/{person['link']}/forget").status_code == 200
    assert client.get(f"/skills/{person['link']}").status_code == 404
    assert client.get("/workshop/mechanics", headers=sign_in(client, "ws-tn-2")).json() == []
    assert client.get(f"/passports/{saved['passport_id']}").json()["confirmed_repairs"] == 1


def test_bad_names_and_links(client):  # noqa: F811
    assert add(client, name="   ").status_code == 422
    assert add(client, link="nope").status_code == 404
