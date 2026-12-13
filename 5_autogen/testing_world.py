from types import coroutine
from autogen_ext.runtimes.grpc import GrpcWorkerAgentRuntimeHost
from test_agent import TestAgent
from test_creator import TestCreator
from test_evaluation import TestEvaluator
from test_tester import TestTester
from autogen_ext.runtimes.grpc import GrpcWorkerAgentRuntime
from autogen_core import AgentId
import messages
import asyncio
import uuid

HOW_MANY_AGENTS = 7

async def create_and_send_message(worker,creator_id,i:int):
    unique_id = str(uuid.uuid4())[:8]
    try:
        result= await worker.send_message(messages.Message(content=f"agent_{i}_{unique_id}.py"), creator_id)
        print(f"[Worker{i}] Received response:{result}")

        if result is None:
            print(f"[Worker {i}] ERROR: result is None")
            return
        
        if result.content is None:
            print(f"[Worker {i}] ERROR: result.content is None")
            return

        with open(f"idea_{i}_unique_id.md","w")as f:
            f.write(result.content)
        
        print(f"[Worker {i}] idea_{i}_unique_id.md written successfully")
        

    except Exception as e:
        print(f"failed to run worker {i} due to exception: {e}")

async def main():
    host= GrpcWorkerAgentRuntimeHost(address="localhost:50051")
    host.start()
    worker= GrpcWorkerAgentRuntime(host_address="localhost:50051")
    await worker.start()
    result1= await TestCreator.register(worker,"Creator",lambda: TestCreator("Creator"))
    result2= await TestEvaluator.register(worker,"Evaluator",lambda: TestEvaluator("Evaluator"))
    result3=await TestTester.register(worker,"Tester",lambda: TestTester("Tester"))

    creator_id = AgentId("Creator", "default")
    evaluator_id = AgentId("Evaluator", "default")
    tester_id= AgentId("Tester", "default")

    coroutines= [create_and_send_message(worker,creator_id,i) for i in range(1,HOW_MANY_AGENTS+1)]
    await asyncio.gather(*coroutines)

    try:
        await worker.stop()
        await host.stop()
    except Exception as e:
        print(e)


if __name__=="__main__":
    asyncio.run(main())


