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

// Path to database (JSON file)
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
 * Returns a list of companies with summary info for the frontend dropdown/grid.
 */
app.get('/api/companies', (req, res) => {
    const data = getDbData();
    const companies = data.map(c => ({
        id: c.id,
        name: c.name,
        sector: c.sector,
        color: c.color,
        overall: c.scores ? c.scores.overall : null
    }));
    res.json(companies);
});


/**
 * 2. GET /api/companies/:id
 * Returns the FULL company object (all years, scores, conclusion, etc.).
 */
app.get('/api/companies/:id', (req, res) => {
    const { id } = req.params;
    const data = getDbData();
    const company = data.find(c => c.id === id);

    if (!company) {
        return res.status(404).json({ error: "Company not found" });
    }

    res.json(company);
});


/**
 * 3. GET /api/companies/:id/esg-data
 * Returns the raw year-by-year data for charts.
 * QUERY PARAMETERS:
 * - ?metric={field_name} : Optional. If provided (e.g., 'scope1' or 'scope_1'),
 *   returns only that field's value and the year.
 */
app.get('/api/companies/:id/esg-data', (req, res) => {
    const { id } = req.params;
    const { metric } = req.query;

    const data = getDbData();
    const company = data.find(c => c.id === id);

    if (!company) {
        return res.status(404).json({ error: "Company not found" });
    }

    const years = company.years || [];

    // If specific metric requested (e.g., for a specific graph line)
    if (metric) {
        // Normalize metric name: support both old (scope_1, scope_2) and new (scope1, scope2) names
        const normalizedMetric = metric.replace('_', '');  // scope_1 -> scope1, scope_2 -> scope2

        // Check if the metric corresponds to a nested scope object
        const validScopeMetrics = ['scope1', 'scope2'];

        if (validScopeMetrics.includes(normalizedMetric)) {
            const filteredData = years.map(y => ({
                year: y.year,
                value: y[normalizedMetric] ? y[normalizedMetric].value : null
            }));

            return res.json({
                company_id: company.id,
                metric: metric,
                data: filteredData
            });
        }

        // For non-scope metrics, try direct field access on the year object
        const sampleYear = years[0];
        if (sampleYear && !(normalizedMetric in sampleYear) && !(metric in sampleYear)) {
            return res.status(400).json({
                error: `Invalid metric '${metric}'. Available metrics: ${Object.keys(sampleYear).filter(k => k !== 'year').join(', ')}`
            });
        }

        const filteredData = years.map(y => ({
            year: y.year,
            value: y[metric] !== undefined ? y[metric] : y[normalizedMetric]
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
 * 4. GET /api/companies/:id/analysis
 * Returns the "Actionable Insights" & Financing Decision.
 * Uses scores from the database and computes emission trends on the fly.
 */
app.get('/api/companies/:id/analysis', (req, res) => {
    const { id } = req.params;
    const data = getDbData();
    const company = data.find(c => c.id === id);

    if (!company) {
        return res.status(404).json({ error: "Company not found" });
    }

    const years = (company.years || []).slice().sort((a, b) => a.year - b.year);
    const scores = company.scores || {};

    // --- ANALYSIS LOGIC ---

    // 1. Calculate Emission Trend (Scope 1)
    let percentChange = 0;
    let trendStatus = "STAGNANT";

    if (years.length >= 2) {
        const firstYear = years[0];
        const lastYear = years[years.length - 1];

        const firstScope1 = firstYear.scope1 ? firstYear.scope1.value : 0;
        const lastScope1 = lastYear.scope1 ? lastYear.scope1.value : 0;

        if (firstScope1 > 0) {
            const emissionChange = lastScope1 - firstScope1;
            percentChange = ((emissionChange / firstScope1) * 100).toFixed(1);
        }

        if (percentChange < -2) trendStatus = "IMPROVING";
        else if (percentChange > 2) trendStatus = "DETERIORATING";
    }

    // 2. Data Reliability from scores
    const isAssured = scores.dataReliability === true;
    const reliability = isAssured ? "HIGH" : "LOW";

    // 3. Strategic Direction & Credibility from scores
    const strategicDirection = scores.strategicDirection || { score: 0, explanation: "" };
    const credibility = scores.credibility || { score: 0, explanation: "" };
    const overallScore = scores.overall || 0;

    // Determine status labels for strategic direction and credibility
    const getStrengthStatus = (score) => {
        if (score >= 70) return "STRONG";
        if (score >= 40) return "MODERATE";
        return "WEAK";
    };

    // 4. Enhanced Financing Decision
    let decision = "REJECT";
    let risk = "HIGH";
    let reasoning = "";

    if (overallScore >= 70 && isAssured) {
        decision = "FINANCE";
        risk = "LOW";
        reasoning = `Strong candidate. Overall score of ${overallScore}/100 with externally assured data. ` +
            `Emissions trend: ${percentChange}%. ` +
            `Strategic direction rated ${getStrengthStatus(strategicDirection.score).toLowerCase()} (${strategicDirection.score}/100). ` +
            `Credibility rated ${getStrengthStatus(credibility.score).toLowerCase()} (${credibility.score}/100).`;
    } else if (overallScore >= 50 || (trendStatus === "IMPROVING" && isAssured)) {
        decision = "CONDITIONAL";
        risk = "MEDIUM";
        reasoning = `Moderate candidate. Overall score of ${overallScore}/100. ` +
            `Emissions trend: ${percentChange}%. ` +
            (isAssured ? "Data is externally assured. " : "Data lacks external assurance - verification recommended. ") +
            `Finance conditional on improvement in weaker areas.`;
    } else {
        decision = "REJECT";
        risk = "HIGH";
        reasoning = `High transition risk. Overall score of ${overallScore}/100. ` +
            `Emissions trend: ${percentChange}%. ` +
            (isAssured ? "" : "Data is not externally assured. ") +
            `Insufficient evidence of credible transition strategy.`;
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
            strategic_direction: {
                score: strategicDirection.score,
                status: getStrengthStatus(strategicDirection.score)
            },
            credibility: {
                score: credibility.score,
                status: getStrengthStatus(credibility.score)
            },
            overall_score: overallScore
        },
        bank_memo: reasoning
    });
});

// Start Server
app.listen(PORT, () => {
    console.log(`Backend running on http://localhost:${PORT}`);
    console.log(`- Companies: http://localhost:${PORT}/api/companies`);
    console.log(`- API Docs:  http://localhost:${PORT}/api-docs`);
});
