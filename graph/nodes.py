from agents.moderator import ModeratorAgent
from agents.opponent import OpponentAgent
from agents.judge import JudgeAgent
from agents.reflection import ReflectionAgent
from agents.reasoning_analyzer import ReasoningAnalyzerAgent
from agents.memory_agent import MemoryAgent
from agents.memory_update_agent import MemoryUpdateAgent
from agents.evidence_agent import EvidenceAgent
from agents.fact_check_agent import FactCheckAgent


moderator = ModeratorAgent()
opponent = OpponentAgent()
judge = JudgeAgent()
reflection = ReflectionAgent()
reasoning_analyzer = ReasoningAnalyzerAgent()
memory = MemoryAgent()
memory_update = MemoryUpdateAgent()
evidence = EvidenceAgent()
fact_check = FactCheckAgent()


def moderator_node(state):
    print("Moderator node reached")
    return moderator.run(state)


def opponent_node(state):
    print("Opponent node reached")
    return opponent.run(state)


def judge_node(state):
    print("Judge node reached")
    return judge.run(state)


def reflection_node(state):
    print("Reflection node reached")
    return reflection.run(state)


def reasoning_analyzer_node(state):
    print("Reasoning Analyzer node reached")
    return reasoning_analyzer.run(state)


def memory_node(state):
    print("Memory node reached")
    return memory.run(state)


def memory_update_node(state):
    print("Memory update node reached")
    return memory_update.run(state)


def evidence_node(state):
    print("Evidence node reached")
    return evidence.run(state)



def fact_check_node(state):
    print("Fact check node reached")
    return fact_check.run(state)
