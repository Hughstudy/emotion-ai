"""LangGraph turn orchestration for the CLI engine and offline evaluations.

Database connections and service callbacks live in closures, not graph state.
There is deliberately no checkpoint backend: SQLite is the single memory owner.
Nodes only read memory; the caller commits a completed turn once.
"""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END


class TurnState(TypedDict, total=False):
    user: str
    mood: str
    safety: str
    skill: str
    reason: str
    reply: str


def build_workflow(engine, conn):
    def safety(state):
        return {"safety": engine.classify(state["user"])}

    def safety_reply(state):
        risk = state["safety"]
        return {
            "reply": engine.CRISIS_RESPONSE if risk == "crisis" else engine.DANGER_RESPONSE,
            "skill": "safety", "reason": f"{risk}-guard", "mood": "high",
        }

    def mood(state):
        label = state.get("mood")
        if label not in {"high", "medium", "low"}:
            label = engine.mood_of(state["user"])
        return {"mood": label}

    def checkin(state):
        system = engine.build_system(conn, state["mood"]) + "\n\n" + engine.CHECKIN_SYSTEM
        reply = engine.chat(system, engine.build_context(conn), state["user"])
        return {"reply": reply, "skill": "checkin", "reason": "explicit-mood-checkin"}

    def route(state):
        stage = engine.get_profile(conn)["stage"]
        if state["user"] == "/today":
            if stage != "rebuilding" or state["mood"] == "high":
                return {"skill": "hold-space", "reason": "exercise-not-now",
                        "reply": "今天可以先不做三件小事练习，也不用勉强找积极的事。你可以从此刻想说的地方开始。"}
            return {"skill": "three-good-things", "reason": "user-requested-exercise"}
        if state["mood"] == "high":
            return {"skill": "hold-space", "reason": "high-emotion-guard"}
        name, reason = engine.skills_mod.route(
            conn, engine.chat, state["user"], state["mood"], stage,
        )
        return {"skill": name, "reason": reason}

    def generate(state):
        system = engine.build_system(conn, state["mood"])
        block = engine.skills_mod.build_skill_system(
            conn, engine.skills_mod.load_skills(), state["skill"],
        )
        if block:
            system += "\n\n" + block
        user = state["user"]
        if user == "/today":
            system += "\n\n" + engine.THREE_GOOD_SYSTEM
            user = "我想做今天三件还行的小事练习。"
        return {"reply": engine.chat(system, engine.build_context(conn), user)}

    builder = StateGraph(TurnState)
    builder.add_node("safety", safety)
    builder.add_node("safety_reply", safety_reply)
    builder.add_node("mood", mood)
    builder.add_node("checkin", checkin)
    builder.add_node("route", route)
    builder.add_node("generate", generate)
    builder.add_edge(START, "safety")
    builder.add_conditional_edges("safety", lambda s: "safety_reply" if s["safety"] != "normal" else "mood")
    builder.add_edge("safety_reply", END)
    builder.add_conditional_edges("mood", lambda s: "checkin" if engine.is_mood_checkin(s["user"]) else "route")
    builder.add_edge("checkin", END)
    builder.add_conditional_edges("route", lambda s: END if s.get("reply") else "generate")
    builder.add_edge("generate", END)
    return builder.compile()
