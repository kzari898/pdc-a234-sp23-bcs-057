# Part V Option B: a Spark standalone cluster on this PC - 1 master + N workers, each its own process (no containers).
# Master UI: http://127.0.0.1:8080   Usage: powershell -File mapreduce\start_cluster.ps1 [-Workers 2]
param([int]$Workers = 2)
$env:SPARK_HOME = python -c "import pyspark, os; print(os.path.dirname(pyspark.__file__))"
$env:PYSPARK_PYTHON = (Get-Command python).Source
$cls = Join-Path $env:SPARK_HOME "bin\spark-class.cmd"
Start-Process $cls -ArgumentList "org.apache.spark.deploy.master.Master --host 127.0.0.1 --port 7077 --webui-port 8080"
Start-Sleep 8
for ($i = 1; $i -le $Workers; $i++) {
    Start-Process $cls -ArgumentList "org.apache.spark.deploy.worker.Worker spark://127.0.0.1:7077 --cores 1 --memory 1g --webui-port $(8080 + $i)"
}
Write-Host "Master + $Workers workers starting. Open http://127.0.0.1:8080 (close the windows to stop)."
