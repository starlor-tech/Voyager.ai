#!/usr/bin/env python
import sys
import warnings
import os

from datetime import datetime
from dotenv import load_dotenv,find_dotenv

from test_service.crew import Chatbot

load_dotenv(find_dotenv())

warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")

os.makedirs('output', exist_ok=True)

question="""
Provide me with all possible optimla solutions for the coding problem
You are given a sack which can hold grain of weight w. You have grains of n different varieties, each weighing weighti kg and having a value of ₹ moneyi. What is the maximum worth of grain the sack can be filled with?

Example:
w: 12
n: 4
Grains (weight, value): [(5, 20), (8, 20), (4, 15), (5, 8)]
Output: 42.50
Explanation: Take 5 kg of 1st grain, 3 kg of 2nd grain and 4 kg of 3rd grain.
Testing
Input Format
The first line contains an integer ‘T’ denoting the number of test cases.

For each test case, the input contains the following lines:

The first line contains two space-separated integers w and n denoting sack weight capacity and number of different grains respectively.
The next n lines, each have two space-separated integers- weighti and valuei denoting the weight and value of each type of grain.
Output Format
One line for each test case, with the maximum worth of grain that can be filled in the sack (accurate upto 2 decimal places).

Sample Input
2
12 4
5 20
8 20
4 15
5 8
10 3
4 8
2 5
3 8
Expected Output
42.50
21.00
Constraints
1 <= t <= 10
1 <= w <= 109
1 <= n <= 5*104
1 <= weighti, valuei <= 104
"""
requirements="""
Provide me with the complete solution of this problem
Make sure the solution that you are going to provide should run completely in one go without any syntax errors
or with any wrong output
Also keep a track of the programs time complexity
The complexity should be O(n) or O(1)
"""
def run():
    """
    Run the crew.
    """
    inputs = {
        'question': question,
        'requirements': requirements
        
    }

    result = Chatbot().crew().kickoff(inputs=inputs)

if __name__ == "__main__":
    run()



