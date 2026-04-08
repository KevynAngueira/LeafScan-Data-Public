#!/bin/bash
sudo docker run -d \
  --name leafscan-data \
  -p 8000:8000 \
  -v /volume/leafscan:/volume/leafscan \
  -v /volume/HealthyDataset:/volume/HealthyDataset \
  leafscan-data:latest