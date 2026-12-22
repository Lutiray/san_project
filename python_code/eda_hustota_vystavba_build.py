"""Z python_code/eda_hustota_vystavba.py a textu v report/eda_hustota_vystavba_text.md sestaví notebook, spustí ho a uloží i HTML."""
import re

import nbformat
from nbclient import NotebookClient
from nbconvert import HTMLExporter

with open("report/eda_hustota_vystavba_text.md", encoding="utf-8") as f:
    text = f.read()
with open("python_code/eda_hustota_vystavba.py", encoding="utf-8") as f:
    kod = f.read()

# text je rozdělený značkami <!-- KLIC -->, split vrací střídavě klíč a text pod ním
casti = re.split(r"^<!-- (\w+) -->\n", text, flags=re.M)
bloky = dict(zip(casti[1::2], casti[2::2]))

# buňky v python_code/eda_hustota_vystavba.py začínají na "# %%", u textových je na dalším řádku jen klíč
nb = nbformat.v4.new_notebook()
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
for bunka in re.split(r"^# %%", kod, flags=re.M)[1:]:
    if bunka.startswith(" [markdown]"):
        klic = bunka.replace(" [markdown]", "").strip().lstrip("# ")
        nb.cells.append(nbformat.v4.new_markdown_cell(bloky[klic].strip()))
    else:
        nb.cells.append(nbformat.v4.new_code_cell(bunka.strip()))

NotebookClient(nb, timeout=600).execute()
nbformat.write(nb, "report/eda_hustota_vystavba.ipynb")

html, _ = HTMLExporter().from_notebook_node(nb)
with open("report/eda_hustota_vystavba.html", "w", encoding="utf-8") as f:
    f.write(html)
print("hotovo")
