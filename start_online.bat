@echo off
title MAS Reliability Observatory - Online Tunnel
rem Install Cloudflare Tunnel from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
echo Starting MAS Reliability Observatory for public online access...
powershell -ExecutionPolicy Bypass -File "%~dp0scripts\start_public_online.ps1"
pause
