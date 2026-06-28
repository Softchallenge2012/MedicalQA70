import asyncio
from lib.agent_sdk import *

if __name__ == "__main__":

	workflow_input = WorkflowInput(input_as_text='chest pain')
	result = asyncio.run(run_workflow(workflow_input))
	print(result)