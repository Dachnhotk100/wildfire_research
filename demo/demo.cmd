@echo off
rem Wildfire smoke segmentation demo. Usage:
rem   demo.cmd                      (all images in demo\images)
rem   demo.cmd D:\photos\fire.jpg   (any image files or folders)
rem   demo.cmd --device cpu         (force CPU)
"%~dp0..\envs\cmp_py38\Scripts\python.exe" "%~dp0demo.py" %*
