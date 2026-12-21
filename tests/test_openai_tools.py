"""Kiểm tra tool schema và SSE bằng bộ đôi kiểm thử, không gọi mạng."""
from contextlib import contextmanager
from types import SimpleNamespace as NS

from ai_assistant import service


def test_strict_tools_and_optional_configuration(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    monkeypatch.delenv("OPENAI_MODEL",raising=False)
    assert service.configured() is False
    tools={o["function"]["name"]:o["function"] for o in service.tool_specs()}
    assert len(tools)==13
    schema=tools["check_build_compatibility"]["parameters"]
    assert tools["check_build_compatibility"]["strict"]
    assert schema["required"]==["items","budget"]
    assert schema["$defs"]["Choice"]["additionalProperties"] is False
    assert "default" not in schema["$defs"]["Choice"]["properties"]["offer_id"]


def test_stream_applies_tools_and_preserves_user_scope(monkeypatch):
    class Completions:
        hits=0

        @contextmanager
        def create(self,**kwargs):
            self.hits+=1
            if self.hits==1:
                call=NS(index=0,id="call_1",function=NS(name="get_user_saved_builds",arguments="{}"))
                yield [NS(choices=[NS(delta=NS(content=None,tool_calls=[call]))])]
            else:
                assert kwargs["messages"][-1]["tool_call_id"]=="call_1"
                yield [NS(choices=[NS(delta=NS(content=t,tool_calls=[]))]) for t in ("Dữ liệu ", "đã xác minh.")]

    class Client:
        def __init__(self,**opts):
            self.chat=NS(completions=Completions())

        def __enter__(self):
            return self

        def __exit__(self,*exc):
            return None

    @contextmanager
    def no_chat_database():
        yield NS(get=lambda *args:None)

    seen=[]
    monkeypatch.setenv("OPENAI_API_KEY","secret-fixture")
    monkeypatch.setenv("OPENAI_MODEL","model-fixture")
    monkeypatch.setattr(service,"OpenAI",Client)
    monkeypatch.setattr(service,"SessionLocal",NS(begin=no_chat_database))
    def tool(name,raw,user):
        seen.append((name,raw,user))
        return []
    monkeypatch.setattr(service,"run_tool",tool)
    result="".join(service.stream(7,23,[{"role":"user","content":"Cấu hình của tôi?"}]))
    assert seen==[("get_user_saved_builds","{}",23)]
    assert "Dữ liệu " in result and "đã xác minh." in result and '"event": "done"' in result
    assert "secret-fixture" not in result
