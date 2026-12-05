import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.path.insert(0, os.path.dirname(__file__))
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from test_pipeline import donnees, FakeSession
import etl

ROOT = os.path.dirname(os.path.dirname(__file__))
SECRETS = {"SUPABASE_URL": "https://x.supabase.co", "SUPABASE_ANON_KEY": "a", "SUPABASE_SERVICE_KEY": "s"}

class Q:
    def __init__(self, rows, boom=False): self.rows, self.boom = rows, boom
    def select(self, *_): return self
    def order(self, *_): return self
    def execute(self):
        if self.boom: raise RuntimeError("db down")
        return type("R", (), {"data": self.rows})()
    def upsert(self, rows, on_conflict=None): self.rows = rows; return self

class Client:
    def __init__(self, rows, boom=False): self.q = Q(rows, boom)
    def table(self, _): return self.q

def run(rows, secrets=SECRETS, boom=False):
    import streamlit as st
    st.cache_data.clear(); st.cache_resource.clear()
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=30)
    at.secrets.update(secrets) if secrets else None
    with patch("supabase.create_client", lambda *a, **k: Client(rows, boom)), \
         patch("app.create_client", lambda *a, **k: Client(rows, boom), create=True):
        at.run()
    return at

def rows_ok():
    return etl.collecter_donnees(FakeSession(donnees()))

def test_app_ok():
    at = run(rows_ok())
    assert not at.exception, at.exception
    assert len(at.tabs) == 3 and len(at.metric) >= 3

def test_secrets_manquants():
    at = run([], secrets={"SUPABASE_URL": "x"})
    assert at.error and "manquants" in at.error[0].value

def test_base_vide():
    at = run([])
    assert at.warning and not at.exception

def test_erreur_db():
    at = run([], boom=True)
    assert at.error and not at.exception
