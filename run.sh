#!/bin/bash
echo "Installing dependencies..."
pip3 install -r requirements.txt
echo ""
echo "Launching HumanTyper..."
python3 main.py