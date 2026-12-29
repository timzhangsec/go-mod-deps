PYTHON ?= python3
GOMOD ?= examples/prometheus/go.mod
PKG ?= github.com/prometheus/common@v0.74.0
OUT := build

.PHONY: install test example push clean

install:
	$(PYTHON) -m pip install -r requirements.txt

test:
	$(PYTHON) -m unittest discover -v

# go.mod -> go mod graph -> dot + svg, for the whole graph and for PKG only
example:
	mkdir -p $(OUT)
	# work on a copy: go may rewrite go.mod
	cp $(GOMOD) $(OUT)/go.mod
	cd $(OUT) && GOFLAGS=-mod=mod go mod graph > graph.txt
	$(PYTHON) gomoddeps.py -i $(OUT)/graph.txt -t dot -o $(OUT)/all.dot
	$(PYTHON) gomoddeps.py -i $(OUT)/graph.txt -t svg -o $(OUT)/all.svg
	$(PYTHON) gomoddeps.py $(PKG) -i $(OUT)/graph.txt -t dot -o $(OUT)/package.dot
	$(PYTHON) gomoddeps.py $(PKG) -i $(OUT)/graph.txt -t svg -o $(OUT)/package.svg

# make push MSG="Fix subgraph output"
push:
	@test -n "$(MSG)" || { echo "Usage: make push MSG='commit subject'"; exit 1; }
	git add -A
	git commit -s -m "$(MSG)"
	git push

clean:
	rm -rf __pycache__ $(OUT)
