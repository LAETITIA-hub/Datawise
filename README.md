## Project group members

Laetitia Kamangu (Group leader)
Joy Muthoni
David Isiye
Humphrey Okoth

# DataWise

DataWise is a Python website for tracking an internet bundle and comparing packages by cost per gigabyte.

You enter a bundle size and what is left. The app calculates what you have used, your average use per day, how long the rest is likely to last, and whether usage has reached a warning limit you choose. A second page ranks packages from the lowest cost per GB to the highest and keeps each validity period in view.

Figures stay in a file on the computer running the app. DataWise does not connect to a mobile network.

## Run it

Python 3.12 or newer is required.

```powershell
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

On macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000).

Windows can also start it with `run.bat`. macOS and Linux can use `sh run.sh`.

## What each page does

- **Check usage** runs the consumption, average, estimate, and alert calculations.
- **Compare bundles** prices each package per GB and sorts the cheapest value first.
- **The project** explains the aim, formulas, requirements, and limitations.

Saved bundles remember readings by date. The latest reading is the one used for remaining data.

## Algorithms

| Step | Formula | Where it lives |
| --- | --- | --- |
| Data consumed | initial − remaining | `DataUsageCalculator.data_consumed` |
| Average usage | consumed ÷ time elapsed | `DataUsageCalculator.average_usage` |
| Estimated time | remaining ÷ average usage | `DataUsageCalculator.estimated_remaining_time` |
| Usage alert | (consumed ÷ initial) × 100, compared with your limit | `DataUsageCalculator.usage_alert` |
| Cost per GB | price ÷ size in GB, lowest first | `DataUsageCalculator.cost_per_gb` and `PackageRanker.rank` |

If average usage is zero, the estimate is withheld and the page says there is insufficient usage information to calculate the estimated time.

## Tests

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests
```

## Limits

Usage depends on the numbers you type. The duration estimate follows those numbers. Package order follows the prices you enter. This version is for one person on one computer.
