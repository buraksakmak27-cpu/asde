from flask import Flask, request, render_template_string, send_file
import subprocess
import os

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<title>ASDE Discovery Engine</title>

<style>
body {
    font-family: Arial;
    background: #f5f6fa;
}

.container {
    width: 500px;
    margin: 120px auto;
    padding: 30px;
    background: white;
    border-radius: 8px;
    box-shadow: 0 5px 20px rgba(0,0,0,0.1);
}

h2 {
    text-align:center;
}

input {
    width:100%;
    padding:10px;
    margin-top:5px;
    margin-bottom:15px;
}

button {
    width:100%;
    padding:12px;
    background:#4CAF50;
    color:white;
    border:none;
    font-size:16px;
    cursor:pointer;
}

button:hover {
    background:#43a047;
}

.download {
    text-align:center;
    margin-top:20px;
}

</style>
</head>

<body>

<div class="container">

<h2>ASDE Discovery Engine</h2>

<form method="post">

Material 1
<input name="m1" value="GaN">

Material 2
<input name="m2" value="Diamond">

<button type="submit">Run Discovery</button>

</form>

{% if pdf %}
<div class="download">

<p><b>Discovery Completed</b></p>

<a href="/download">Download PDF Report</a>

</div>
{% endif %}

</div>

</body>
</html>
"""

PDF_PATH = None

@app.route("/", methods=["GET","POST"])
def index():
    global PDF_PATH

    if request.method == "POST":

        m1 = request.form["m1"]
        m2 = request.form["m2"]

        subprocess.run(["python","run_asde.py","--m1",m1,"--m2",m2])

        outdir = "outputs"

        files = [f for f in os.listdir(outdir) if f.endswith(".pdf")]

        files.sort(
            key=lambda x: os.path.getmtime(os.path.join(outdir,x)),
            reverse=True
        )

        if files:
            PDF_PATH = os.path.join(outdir, files[0])

        return render_template_string(HTML, pdf=True)

    return render_template_string(HTML, pdf=False)

@app.route("/download")
def download():
    global PDF_PATH
    return send_file(PDF_PATH, as_attachment=True)

if __name__ == "__main__":
    app.run(port=5000)