#!/usr/bin/env python
import sys
import warnings
from dotenv import load_dotenv
import os
from datetime import datetime
from analyser.crew import Analyser

load_dotenv()
os.environ['SERPER_API_KEY'] = os.getenv('SERPER_API_KEY')
warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")
def run():
    """Run the crew."""
    inputs= {
        'sector': 'Artificial intelligence in medical industry'
    }

    result=Analyser().crew().kickoff(inputs={"sector":inputs})

    print("\n\n=== FINAL DECISION ===\n\n")
    print(result.raw)

    if __name__ == "__main__":
        run()


