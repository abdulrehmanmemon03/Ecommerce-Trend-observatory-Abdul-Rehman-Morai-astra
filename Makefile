.PHONY: install run test
install:
	python -m pip install -r requirements.txt
run:
	streamlit run main.py
test:
	pytest -q
