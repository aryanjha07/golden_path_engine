.PHONY: test demo dashboard clean

test:
	python3 -m unittest discover -s tests -v

demo:
	python3 -m pathengine plan --provider rules --name orders-api "Create a public Python FastAPI service with a private PostgreSQL database and autoscaling between 2 and 6 replicas"

dashboard:
	python3 -m pathengine serve

clean:
	python3 -c 'import shutil; [shutil.rmtree(p, ignore_errors=True) for p in (".pathengine", "generated")]'
