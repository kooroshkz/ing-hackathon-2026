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

// --- SCORE CALCULATION FUNCTIONS ---

/**
 * Calculate emission score (0-100)
 * Based on emission trend over the years
 */
const calculateEmissionScore = (years) => {
    if (years.length < 2) return 50;
    
    const sortedYears = [...years].sort((a, b) => a.year - b.year);
    const firstYear = sortedYears[0];
    const lastYear = sortedYears[sortedYears.length - 1];
    
    const firstTotal = firstYear.scope1.value + firstYear.scope2.value;
    const lastTotal = lastYear.scope1.value + lastYear.scope2.value;
    
    const percentChange = ((lastTotal - firstTotal) / firstTotal) * 100;
    
    // Score: -20% change = 100, 0% = 50, +20% = 0
    let score = 50 - (percentChange * 2.5);
    return Math.max(0, Math.min(100, Math.round(score)));
};

/**
 * Check data reliability based on assurance
 */
const calculateDataReliability = (years) => {
    if (years.length === 0) return false;
    const sortedYears = [...years].sort((a, b) => a.year - b.year);
    return sortedYears[sortedYears.length - 1].assurance;
};

/**
 * Calculate strategic direction score (0-100)
 * Based on target ambition and action plans
 */
const calculateStrategicDirection = (years) => {
    if (years.length === 0) return { score: 0, explanation: "No data available" };
    
    const sortedYears = [...years].sort((a, b) => a.year - b.year);
    const latestYear = sortedYears[sortedYears.length - 1];
    const targets = latestYear.targets || [];
    
    let score = 0;
    let factors = [];
    
    // Get the most ambitious target
    const scope1Target = targets.find(t => t.type === 'scope1');
    const scope2Target = targets.find(t => t.type === 'scope2');
    const maxReduction = Math.max(
        scope1Target?.reductionPercent || 0,
        scope2Target?.reductionPercent || 0
    );
    
    // Target ambition (up to 50 points)
    if (maxReduction >= 30) {
        score += 50;
        factors.push("ambitious reduction target (30%+)");
    } else if (maxReduction >= 20) {
        score += 35;
        factors.push("moderate reduction target (20-29%)");
    } else if (maxReduction >= 10) {
        score += 20;
        factors.push("weak reduction target (10-19%)");
    } else if (maxReduction > 0) {
        score += 10;
        factors.push("minimal reduction target (<10%)");
    } else {
        factors.push("no formal reduction target");
    }
    
    // Bonus for having both scope targets
    if (scope1Target && scope2Target) {
        score += 10;
        factors.push("targets both scope 1 and scope 2");
    }
    
    // Action plan quality (up to 20 points)
    const actionPlanLength = latestYear.actionPlan?.length || 0;
    if (actionPlanLength > 150) {
        score += 20;
        factors.push("detailed action plan");
    } else if (actionPlanLength > 80) {
        score += 15;
        factors.push("moderate action plan");
    } else if (actionPlanLength > 0) {
        score += 10;
        factors.push("basic action plan");
    }
    
    // Target year proximity (up to 20 points) - use earliest target year
    const targetYears = targets.map(t => t.targetYear).filter(y => y);
    const earliestTargetYear = targetYears.length > 0 ? Math.min(...targetYears) : null;
    
    if (earliestTargetYear) {
        const yearsToTarget = earliestTargetYear - new Date().getFullYear();
        if (yearsToTarget <= 5 && yearsToTarget > 0) {
            score += 20;
            factors.push("near-term target deadline");
        } else if (yearsToTarget <= 10) {
            score += 15;
            factors.push("medium-term target deadline");
        } else {
            score += 5;
            factors.push("long-term target deadline");
        }
    }
    
    return {
        score: Math.min(100, score),
        explanation: `Score based on: ${factors.join(", ")}`
    };
};

/**
 * Calculate credibility score (0-100)
 * Based on historical performance vs targets
 */
const calculateCredibility = (years) => {
    if (years.length < 2) return { score: 50, explanation: "Insufficient historical data" };
    
    const sortedYears = [...years].sort((a, b) => a.year - b.year);
    let score = 50; // Base score
    let factors = [];
    
    // Check if emissions are trending in the right direction
    const firstYear = sortedYears[0];
    const lastYear = sortedYears[sortedYears.length - 1];
    const firstTotal = firstYear.scope1.value + firstYear.scope2.value;
    const lastTotal = lastYear.scope1.value + lastYear.scope2.value;
    
    if (lastTotal < firstTotal) {
        const reduction = ((firstTotal - lastTotal) / firstTotal) * 100;
        score += Math.min(30, reduction * 2);
        factors.push(`achieved ${reduction.toFixed(1)}% emission reduction`);
    } else {
        const increase = ((lastTotal - firstTotal) / firstTotal) * 100;
        score -= Math.min(30, increase * 2);
        factors.push(`emissions increased by ${increase.toFixed(1)}%`);
    }
    
    // Assurance consistency
    const assuredYears = sortedYears.filter(y => y.assurance).length;
    if (assuredYears === sortedYears.length) {
        score += 20;
        factors.push("consistent third-party assurance");
    } else if (assuredYears > 0) {
        score += 10;
        factors.push("partial third-party assurance");
    } else {
        factors.push("no third-party assurance");
    }
    
    return {
        score: Math.max(0, Math.min(100, Math.round(score))),
        explanation: `Score based on: ${factors.join(", ")}`
    };
};

/**
 * Calculate overall score
 */
const calculateOverallScore = (emission, strategicDirection, credibility, dataReliability) => {
    const reliabilityBonus = dataReliability ? 10 : 0;
    const weightedScore = (
        emission * 0.35 +
        strategicDirection.score * 0.30 +
        credibility.score * 0.25 +
        reliabilityBonus
    );
    return Math.round(weightedScore);
};

/**
 * Generate conclusion based on scores
 */
const generateConclusion = (scores, companyName) => {
    const { overall, emission, dataReliability, strategicDirection, credibility } = scores;
    
    if (overall >= 70 && dataReliability) {
        return `FINANCE: ${companyName} demonstrates strong ESG performance with ${emission}% emission score, verified data, and credible transition strategy. Recommended for sustainable financing.`;
    } else if (overall >= 50 && !dataReliability) {
        return `CONDITIONAL: ${companyName} shows moderate ESG performance but lacks third-party data verification. Finance conditional on obtaining external assurance.`;
    } else if (overall >= 50) {
        return `CONDITIONAL: ${companyName} has mixed ESG performance. Strategic direction score of ${strategicDirection.score}% suggests room for improvement. Consider financing with sustainability-linked covenants.`;
    } else {
        return `REJECT: ${companyName} presents high transition risk with overall score of ${overall}%. ${credibility.explanation}. Not recommended for sustainable financing at this time.`;
    }
};

/**
 * Build complete Company object with calculated scores
 */
const buildCompanyResponse = (rawCompany) => {
    const emission = calculateEmissionScore(rawCompany.years);
    const dataReliability = calculateDataReliability(rawCompany.years);
    const strategicDirection = calculateStrategicDirection(rawCompany.years);
    const credibility = calculateCredibility(rawCompany.years);
    const overall = calculateOverallScore(emission, strategicDirection, credibility, dataReliability);
    
    const scores = {
        emission,
        dataReliability,
        strategicDirection,
        credibility,
        overall
    };
    
    return {
        id: rawCompany.name,
        name: rawCompany.name,
        years: rawCompany.years,
        scores,
        conclusion: generateConclusion(scores, rawCompany.name)
    };
};

// --- ROUTES ---

app.get('/', (req, res) => {
    res.redirect('/api-docs');
});

/**
 * 1. GET /api/companies
 * Returns a list of all companies with full data and calculated scores.
 */
app.get('/api/companies', (req, res) => {
    const data = getDbData();
    const companies = data.map(buildCompanyResponse);
    res.json(companies);
});

/**
 * 2. GET /api/companies/:id
 * Returns a single company with full data and calculated scores.
 */
app.get('/api/companies/:id', (req, res) => {
    const { id } = req.params;
    const data = getDbData();
    const rawCompany = data.find(c => c.name === id);

    if (!rawCompany) {
        return res.status(404).json({ error: "Company not found" });
    }

    res.json(buildCompanyResponse(rawCompany));
});

/**
 * 3. GET /api/companies/:id/years
 * Returns yearly data for a specific company.
 * QUERY PARAMETERS:
 * - ?year={year} : Optional. If provided, returns data for that specific year only.
 */
app.get('/api/companies/:id/years', (req, res) => {
    const { id } = req.params;
    const { year } = req.query;
    const data = getDbData();
    const company = data.find(c => c.name === id);

    if (!company) {
        return res.status(404).json({ error: "Company not found" });
    }

    if (year) {
        const yearData = company.years.find(y => y.year === parseInt(year));
        if (!yearData) {
            return res.status(404).json({ error: `No data found for year ${year}` });
        }
        return res.json({
            companyId: company.name,
            name: company.name,
            ...yearData
        });
    }

    res.json({
        companyId: company.name,
        name: company.name,
        years: company.years
    });
});

/**
 * 4. GET /api/companies/:id/scores
 * Returns only the calculated scores for a company.
 */
app.get('/api/companies/:id/scores', (req, res) => {
    const { id } = req.params;
    const data = getDbData();
    const rawCompany = data.find(c => c.name === id);

    if (!rawCompany) {
        return res.status(404).json({ error: "Company not found" });
    }

    const company = buildCompanyResponse(rawCompany);
    
    res.json({
        companyId: company.id,
        name: company.name,
        scores: company.scores,
        conclusion: company.conclusion
    });
});

// Start Server
app.listen(PORT, () => {
    console.log(`Backend running on http://localhost:${PORT}`);
    console.log(`- API Docs: http://localhost:${PORT}/api-docs`);
    console.log(`- Companies: http://localhost:${PORT}/api/companies`);
});