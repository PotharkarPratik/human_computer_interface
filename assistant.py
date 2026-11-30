import threading
import subprocess

def run_IEI():
    subprocess.run(["python", "IEI.py"])

def run_jarvis():
    subprocess.run(["python", "jarvis.py"])

if __name__ == "__main__":
    t1 = threading.Thread(target=run_IEI, daemon=True)
    t2 = threading.Thread(target=run_jarvis, daemon=True)

    t1.start()
    t2.start()

    t1.join()
    t2.join()
