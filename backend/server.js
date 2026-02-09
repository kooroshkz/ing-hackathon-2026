const express = require('express');
const cors = require('cors');
const swaggerUi = require('swagger-ui-express');
const YAML = require('yamljs');
const fs = require('fs');
const path = require('path');

const app = express();
const PORT = 3000;
const swaggerDocument = YAML.load('./swagger.yaml');

// Middleware
app.use(cors());
app.use(express.json());
app.use('/api-docs', swaggerUi.serve, swaggerUi.setup(swaggerDocument));

// Path to puppet database (JSON file)
const DB_PATH = path.join(__dirname, 'database.json');

const getDbData = () => {
    try {
        const data = fs.readFileSync(DB_PATH, 'utf8');
        return JSON.parse(data);
    } catch (err) {
        console.error("Error reading database:", err);
        return [];
    }
};

// --- ROUTES ---

app.get('/', (req, res) => {
    res.redirect('/api-docs');
});


/**
 * 1. GET /api/companies
 * Returns a list of companies for the frontend dropdown/grid.
 */
app.get('/api/companies', (req, res) => {
    const data = getDbData();
    const companies = data.map(c => ({
        id: c.id,
        name: c.name,
        sector: c.sector
    }));
    res.json(companies);
});

/**
 * 2. GET /api/companies/:id/esg-data
 * Returns the raw 3-year data for charts.
 * * QUERY PARAMETERS:
 * - ?metric={field_name} : Optional. If provided (e.g., 'scope_1'), returns only that field and the year.
 * Useful for creating linear graphs without fetching everything.
 */
app.get('/api/companies/:id/esg-data', (req, res) => {
    const { id } = req.params;
    const { metric } = req.query; // e.g. "scope_1", "scope_2", "assurance"

    const data = getDbData();
    const company = data.find(c => c.id === id);

    if (!company) {
        return res.status(404).json({ error: "Company not found" });
    }

    // If specific metric requested (e.g., for a specific graph line)
    if (metric) {
        // Validation: Check if the metric actually exists in the reports
        const sampleReport = company.reports[0];
        if (sampleReport && !(metric in sampleReport)) {
            return res.status(400).json({ 
                error: `Invalid metric '${metric}'. Available metrics: ${Object.keys(sampleReport).filter(k => k !== 'year').join(', ')}` 
            });
        }

        // Map data to simple { year, value } format for frontend graphs
        const filteredData = company.reports.map(r => ({
            year: r.year,
            value: r[metric]
        }));

        return res.json({
            company_id: company.id,
            metric: metric,
            data: filteredData
        });
    }

    // Default: Return full company data object
    res.json(company);
});

/**
 * 3. GET /api/companies/:id/analysis
 * Returns the "Actionable Insights" & Financing Decision.
 * This logic runs ON THE FLY based on the numbers in the JSON.
 */
app.get('/api/companies/:id/analysis', (req, res) => {
    const { id } = req.params;
    const data = getDbData();
    const company = data.find(c => c.id === id);

    if (!company) {
        return res.status(404).json({ error: "Company not found" });
    }

    const reports = company.reports;
    // Sort by year just in case
    reports.sort((a, b) => a.year - b.year);

    // --- ANALYSIS LOGIC ---
    
    // 1. Calculate Emission Trend (Scope 1)
    const firstYear = reports[0];
    const lastYear = reports[reports.length - 1];
    
    const emissionChange = lastYear.scope_1 - firstYear.scope_1;
    const percentChange = ((emissionChange / firstYear.scope_1) * 100).toFixed(1);
    
    let trendStatus = "STAGNANT";
    if (percentChange < -2) trendStatus = "IMPROVING";
    if (percentChange > 2) trendStatus = "DETERIORATING";

    // 2. Check Assurance (Data Reliability)
    const isAssured = lastYear.assurance; // Check the latest year
    const reliability = isAssured ? "HIGH" : "LOW";

    // 3. Financing Decision (The Algorithm)
    let decision = "REJECT";
    let risk = "HIGH";
    let reasoning = "";

    if (trendStatus === "IMPROVING" && isAssured) {
        decision = "FINANCE";
        risk = "LOW";
        reasoning = `Strong candidate. Emissions reduced by ${Math.abs(percentChange)}% and data is externally assured.`;
    } else if (trendStatus === "IMPROVING" && !isAssured) {
        decision = "CONDITIONAL";
        risk = "MEDIUM";
        reasoning = `Emissions are dropping (${Math.abs(percentChange)}%), but lack of verification poses a reliability risk. Finance conditional on future audit.`;
    } else {
        decision = "REJECT";
        risk = "HIGH";
        reasoning = `High transition risk. Emissions increased by ${percentChange}% over the 3-year period.`;
    }

    // Response Structure
    res.json({
        company_id: company.id,
        financing_recommendation: decision,
        risk_profile: risk,
        scorecard: {
            emission_trend: {
                status: trendStatus,
                value: `${percentChange}%`
            },
            data_reliability: {
                status: reliability,
                verified: isAssured
            },
            target_ambition: {
                current_target: `${lastYear.target_reduction_percent}%`,
                status: lastYear.target_reduction_percent > 20 ? "AMBITIOUS" : "WEAK"
            }
        },
        bank_memo: reasoning
    });
});

// Start Server
app.listen(PORT, () => {
    console.log(`Backend running on http://localhost:${PORT}`);
    console.log(`- Companies: http://localhost:${PORT}/api/companies`);
});