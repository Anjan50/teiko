.PHONY: setup pipeline dashboard

setup:
	python -m pip install -r requirements.txt

pipeline:
	python load_data.py
	python generate_analysis.py

dashboard:
	streamlit run dashboard.py
