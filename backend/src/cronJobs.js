const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');
const {
  getPredictionsCollection,
  getPredictionRunLogsCollection,
  getFloodSensorsCollection,
  getIncidentsCollection,
} = require('./config/db');
const { createIncidentDoc } = require('./models/incidentModel');
const {
  INCIDENT_STATUSES,
  INCIDENT_SEVERITIES,
  INCIDENT_TYPES,
} = require('./constants/incident');

const PYTHON_AGENT_SCRIPT = path.resolve(
  __dirname,
  '..',
  '..',
  'ai-engine',
  'prediction-agent',
  'run_predictions.py'
);

const ASSAM_BOUNDS = {
  minLat: 24.0,
  maxLat: 28.2,
  minLng: 89.7,
  maxLng: 96.1,
};

const ASSAM_FALLBACK_TARGETS = [
  { city: 'Guwahati', address: 'Guwahati Lowlands', lat: 26.1445, lng: 91.7362, exposure: 1.15, landslideExposure: 1.2 },
  { city: 'Silchar', address: 'Silchar Basin', lat: 24.8333, lng: 92.7789, exposure: 1.2, landslideExposure: 1.15 },
  { city: 'Dibrugarh', address: 'Dibrugarh Riverbank', lat: 27.4728, lng: 94.9120, exposure: 1.08, landslideExposure: 0.95 },
  { city: 'Tezpur', address: 'Tezpur Floodplain', lat: 26.6528, lng: 92.7926, exposure: 1.07, landslideExposure: 1.02 },
  { city: 'Jorhat', address: 'Jorhat Urban Basin', lat: 26.7509, lng: 94.2037, exposure: 1.06, landslideExposure: 0.92 },
];

const RUN_STATE_PATH = process.env.PREDICTION_RUN_STATE_PATH || path.join(os.tmpdir(), 'surakshanet', 'prediction-agent-state.json');
const MIN_DELAY_MINUTES = 5;
const DEFAULT_DELAY_MINUTES = 30;

let nextRunTimer = null;
let isPredictionJobRunning = false;

function isWithinAssam(lat, lng) {
  return (
    Number.isFinite(lat) &&
    Number.isFinite(lng) &&
    lat >= ASSAM_BOUNDS.minLat &&
    lat <= ASSAM_BOUNDS.maxLat &&
    lng >= ASSAM_BOUNDS.minLng &&
    lng <= ASSAM_BOUNDS.maxLng
  );
}

function dedupeTargets(targets) {
  const byCoordinate = new Map();

  targets.forEach((target) => {
    const lat = Number(target.lat);
    const lng = Number(target.lng);
    if (!isWithinAssam(lat, lng)) {
      return;
    }

    const key = `${lat.toFixed(3)}:${lng.toFixed(3)}`;
    if (!byCoordinate.has(key)) {
      byCoordinate.set(key, {
        city: target.city || target.name || 'Assam',
        address: target.address || target.city || 'Assam',
        lat,
        lng,
        exposure: Number.isFinite(Number(target.exposure)) ? Number(target.exposure) : 1.05,
        landslideExposure: Number.isFinite(Number(target.landslideExposure))
          ? Number(target.landslideExposure)
          : 1.0,
      });
    }
  });

  return Array.from(byCoordinate.values());
}

function ensureRuntimeDirectory() {
  fs.mkdirSync(path.dirname(RUN_STATE_PATH), { recursive: true });
}

function loadRunState() {
  try {
    if (!fs.existsSync(RUN_STATE_PATH)) {
      return { lastRunAt: null, predictionsById: {} };
    }

    const raw = fs.readFileSync(RUN_STATE_PATH, 'utf8');
    return JSON.parse(raw);
  } catch (error) {
    console.warn('[CRON AGENT] Could not read previous run state:', error.message || error);
    return { lastRunAt: null, predictionsById: {} };
  }
}

function saveRunState(state) {
  try {
    ensureRuntimeDirectory();
    fs.writeFileSync(RUN_STATE_PATH, JSON.stringify(state, null, 2), 'utf8');
  } catch (error) {
    console.warn('[CRON AGENT] Could not save run state:', error.message || error);
  }
}

function normalizeSeverityValue(severity) {
  const normalized = String(severity || '').toUpperCase();
  if (normalized === INCIDENT_SEVERITIES.CRITICAL) return 4;
  if (normalized === INCIDENT_SEVERITIES.HIGH) return 3;
  if (normalized === INCIDENT_SEVERITIES.MEDIUM) return 2;
  return 1;
}

function summaryKeyForPrediction(prediction) {
  return String(prediction.id || `${prediction.type}:${prediction.location?.lat}:${prediction.location?.lng}`);
}

function summarizePredictions(predictions) {
  return predictions.reduce((accumulator, prediction) => {
    const key = summaryKeyForPrediction(prediction);
    accumulator[key] = {
      id: prediction.id,
      type: prediction.type,
      severity: prediction.severity,
      severityRank: normalizeSeverityValue(prediction.severity),
      confidence_score: Number(prediction.confidence_score ?? prediction.confidence ?? 0),
      rainfall24hMm: Number(prediction.rainfall24hMm ?? 0),
      rainfall48hMm: Number(prediction.rainfall48hMm ?? 0),
      max3hRainMm: Number(prediction.max3hRainMm ?? 0),
      location: prediction.location,
      evidence_ids: prediction.evidence_ids || [],
      decision_trace: prediction.decision_trace || [],
      locality_profile: prediction.locality_profile || null,
    };
    return accumulator;
  }, {});
}

function computeSharpChange(currentSummaries, previousSummaries) {
  let sharpChangeDetected = false;
  let maxRainDelta = 0;
  let maxConfidenceDelta = 0;

  Object.entries(currentSummaries).forEach(([predictionId, current]) => {
    const previous = previousSummaries?.[predictionId];
    if (!previous) {
      if (current.severityRank >= 3 || current.confidence_score >= 55) {
        sharpChangeDetected = true;
      }
      return;
    }

    const rainDelta = Math.abs(current.rainfall24hMm - Number(previous.rainfall24hMm || 0));
    const rain48Delta = Math.abs(current.rainfall48hMm - Number(previous.rainfall48hMm || 0));
    const confidenceDelta = Math.abs(current.confidence_score - Number(previous.confidence_score || 0));

    maxRainDelta = Math.max(maxRainDelta, rainDelta, rain48Delta);
    maxConfidenceDelta = Math.max(maxConfidenceDelta, confidenceDelta);

    if (rainDelta >= 12 || rain48Delta >= 18 || confidenceDelta >= 18) {
      sharpChangeDetected = true;
    }
  });

  return { sharpChangeDetected, maxRainDelta, maxConfidenceDelta };
}

function computeNextDelayMinutes({ currentSummaries, previousSummaries }) {
  const summaries = Object.values(currentSummaries);
  if (summaries.length === 0) {
    return DEFAULT_DELAY_MINUTES;
  }

  const maxSeverityRank = Math.max(...summaries.map((item) => item.severityRank));
  const maxConfidence = Math.max(...summaries.map((item) => item.confidence_score));
  const { sharpChangeDetected, maxRainDelta } = computeSharpChange(currentSummaries, previousSummaries);

  if (sharpChangeDetected || maxRainDelta >= 15 || maxSeverityRank >= 4 || maxConfidence >= 80) {
    return 10;
  }

  if (maxSeverityRank >= 3 || maxConfidence >= 65) {
    return 15;
  }

  if (maxSeverityRank >= 2 || maxConfidence >= 50) {
    return 20;
  }

  return DEFAULT_DELAY_MINUTES;
}

function shouldCreateAlertFromPrediction(prediction) {
  const severityRank = normalizeSeverityValue(prediction.severity);
  const confidenceScore = Number(prediction.confidence_score ?? prediction.confidence ?? 0);
  return severityRank >= 3 || confidenceScore >= 65;
}

function buildPredictionIncidentPayload(prediction) {
  const alertPriority = normalizeSeverityValue(prediction.severity) >= 4 ? INCIDENT_SEVERITIES.CRITICAL : INCIDENT_SEVERITIES.HIGH;
  return createIncidentDoc(
    {
      type: INCIDENT_TYPES.DISASTER,
      location: prediction.location,
      description: prediction.description,
      severity: alertPriority,
      reportedBy: 'FLOOD_PREDICTION_AGENT',
    },
    INCIDENT_TYPES.DISASTER
  );
}

async function collectAssamTargets() {
  const sensorDocs = await getFloodSensorsCollection()
    .find({ status: 'ACTIVE' }, { projection: { _id: 0, sensorName: 1, zone: 1, lat: 1, lng: 1 } })
    .limit(120)
    .toArray();

  const incidentDocs = await getIncidentsCollection()
    .find(
      { status: { $in: ['PENDING', 'ACCEPTED'] } },
      { projection: { _id: 0, location: 1, type: 1 } }
    )
    .sort({ timestamp: -1 })
    .limit(200)
    .toArray();

  const sensorTargets = sensorDocs.map((sensor) => ({
    city: sensor.zone || 'Assam',
    address: `${sensor.zone || 'Assam'} (${sensor.sensorName || 'Flood Sensor'})`,
    lat: Number(sensor.lat),
    lng: Number(sensor.lng),
    exposure: 1.12,
    landslideExposure: 1.08,
  }));

  const incidentTargets = incidentDocs
    .map((incident) => ({
      city: incident?.location?.address || 'Assam',
      address: incident?.location?.address || 'Incident Zone',
      lat: Number(incident?.location?.lat),
      lng: Number(incident?.location?.lng),
      exposure: incident?.type === 'DISASTER' ? 1.14 : 1.05,
      landslideExposure: incident?.type === 'DISASTER' ? 1.1 : 1.0,
    }));

  const combined = dedupeTargets([...sensorTargets, ...incidentTargets]);
  return combined.length > 0 ? combined : ASSAM_FALLBACK_TARGETS;
}

function resolvePythonExecutable() {
  const localVenvPython = path.resolve(__dirname, '..', '.venv', 'Scripts', 'python.exe');
  if (fs.existsSync(localVenvPython)) {
    return localVenvPython;
  }

  return process.env.PYTHON_EXECUTABLE || 'python';
}

function parseAgentOutput(stdout) {
  const output = String(stdout || '').trim();
  if (!output) {
    throw new Error('Python prediction agent returned no output');
  }

  return JSON.parse(output);
}

async function syncPredictionAlerts(predictions, incidentsCollection) {
  const predictionMap = new Map(
    predictions
      .filter(shouldCreateAlertFromPrediction)
      .map((prediction) => [prediction.id, prediction])
  );

  const existingAlerts = await incidentsCollection
    .find({
      reportedBy: 'FLOOD_PREDICTION_AGENT',
      sourcePredictionId: { $exists: true },
      status: { $in: [INCIDENT_STATUSES.PENDING, INCIDENT_STATUSES.ACCEPTED] },
    })
    .toArray();

  for (const prediction of predictionMap.values()) {
    const existingAlert = existingAlerts.find((incident) => incident.sourcePredictionId === prediction.id);
    const alertSeverity = normalizeSeverityValue(prediction.severity) >= 4 ? INCIDENT_SEVERITIES.CRITICAL : INCIDENT_SEVERITIES.HIGH;
    const payload = buildPredictionIncidentPayload(prediction);

    if (existingAlert) {
      await incidentsCollection.updateOne(
        { id: existingAlert.id },
        {
          $set: {
            location: payload.location,
            description: payload.description,
            severity: alertSeverity,
            sourcePredictionType: prediction.type,
            sourcePredictionSeverity: prediction.severity,
            sourcePredictionConfidence: Number(prediction.confidence_score ?? prediction.confidence ?? 0),
            predictionEvidenceIds: prediction.evidence_ids || [],
            predictionDecisionTrace: prediction.decision_trace || [],
            localityProfile: prediction.locality_profile || null,
            updatedAt: new Date().toISOString(),
            status: INCIDENT_STATUSES.PENDING,
          },
        }
      );
      continue;
    }

    const enrichedIncident = {
      ...payload,
      sourcePredictionId: prediction.id,
      sourcePredictionType: prediction.type,
      sourcePredictionSeverity: prediction.severity,
      sourcePredictionConfidence: Number(prediction.confidence_score ?? prediction.confidence ?? 0),
      predictionEvidenceIds: prediction.evidence_ids || [],
      predictionDecisionTrace: prediction.decision_trace || [],
      localityProfile: prediction.locality_profile || null,
      expiresAt: new Date(Date.now() + 6 * 60 * 60 * 1000).toISOString(),
      predictionAlertType: 'AUTOMATED_DISASTER_ALERT',
      updatedAt: new Date().toISOString(),
    };

    await incidentsCollection.insertOne(enrichedIncident);
  }

  const activePredictionIds = new Set(Array.from(predictionMap.keys()));
  const staleAlerts = existingAlerts.filter((incident) => !activePredictionIds.has(incident.sourcePredictionId));

  for (const staleAlert of staleAlerts) {
    await incidentsCollection.updateOne(
      { id: staleAlert.id },
      {
        $set: {
          status: INCIDENT_STATUSES.RESOLVED,
          resolvedAt: new Date().toISOString(),
          updatedAt: new Date().toISOString(),
        },
      }
    );
  }
}

async function runDisasterPredictionAgent(triggerReason = 'scheduled') {
  if (isPredictionJobRunning) {
    console.log('[CRON AGENT] Prediction job skipped because a previous run is still active.');
    return DEFAULT_DELAY_MINUTES;
  }

  isPredictionJobRunning = true;
  console.log(`[CRON AGENT] Running Python prediction agent (${triggerReason})...`);

  try {
    if (!fs.existsSync(PYTHON_AGENT_SCRIPT)) {
      throw new Error(`Prediction agent script not found at ${PYTHON_AGENT_SCRIPT}`);
    }

    const pythonExecutable = resolvePythonExecutable();
    const targets = await collectAssamTargets();
    const execution = spawnSync(pythonExecutable, [PYTHON_AGENT_SCRIPT], {
      cwd: path.dirname(PYTHON_AGENT_SCRIPT),
      input: JSON.stringify({ targets }),
      env: {
        ...process.env,
        PYTHONIOENCODING: 'utf-8',
      },
      encoding: 'utf8',
      maxBuffer: 10 * 1024 * 1024,
    });

    if (execution.error) {
      throw execution.error;
    }

    if (execution.status !== 0) {
      throw new Error(
        execution.stderr?.trim() ||
        `Prediction agent exited with code ${execution.status}`
      );
    }

    const predictions = parseAgentOutput(execution.stdout);
    const predictionsCollection = getPredictionsCollection();
    const incidentsCollection = getIncidentsCollection();
    const runLogsCollection = getPredictionRunLogsCollection();
    const previousState = loadRunState();
    const currentSummaries = summarizePredictions(predictions);
    const nextDelayMinutes = computeNextDelayMinutes({ currentSummaries, previousSummaries: previousState.predictionsById });

    await predictionsCollection.deleteMany({});
    await predictionsCollection.insertMany(
      predictions.map((prediction) => ({
        ...prediction,
        expiresAt: new Date(Date.now() + 6 * 60 * 60 * 1000),
      }))
    );

    await syncPredictionAlerts(predictions, incidentsCollection);

    const maxConfidence = predictions.reduce((maximum, prediction) => {
      return Math.max(maximum, Number(prediction.confidence_score ?? prediction.confidence ?? 0));
    }, 0);

    await runLogsCollection.insertOne({
      runId: new Date().toISOString(),
      triggerReason,
      createdAt: new Date().toISOString(),
      targetsCount: Array.isArray(targets) ? targets.length : 0,
      predictionCount: predictions.length,
      maxConfidence,
      nextDelayMinutes,
      sharpChangeDetected: computeSharpChange(currentSummaries, previousState.predictionsById).sharpChangeDetected,
      summaries: currentSummaries,
      predictionIds: predictions.map((prediction) => prediction.id),
    });

    saveRunState({
      lastRunAt: new Date().toISOString(),
      predictionsById: currentSummaries,
      nextDelayMinutes,
    });

    console.log(`[CRON AGENT] Saved ${predictions.length} prediction(s) from Python agent to DB.`);

    return nextDelayMinutes;
  } catch (error) {
    console.error('[CRON AGENT] Prediction job failed:', error.message || error);
    return DEFAULT_DELAY_MINUTES;
  } finally {
    isPredictionJobRunning = false;
  }
}

function scheduleNextRun(delayMinutes, triggerReason = 'scheduled') {
  if (nextRunTimer) {
    clearTimeout(nextRunTimer);
  }

  const safeDelayMinutes = Math.max(MIN_DELAY_MINUTES, Number(delayMinutes) || DEFAULT_DELAY_MINUTES);
  console.log(`[CRON AGENT] Next prediction check in ${safeDelayMinutes} minute(s) (${triggerReason}).`);
  nextRunTimer = setTimeout(async () => {
    const nextDelayMinutes = await runDisasterPredictionAgent(triggerReason);
    scheduleNextRun(nextDelayMinutes, 'adaptive-follow-up');
  }, safeDelayMinutes * 60 * 1000);
}

function initCronJobs() {
  // Start immediately on startup, then self-schedule adaptively.
  runDisasterPredictionAgent('startup').then((nextDelayMinutes) => {
    scheduleNextRun(nextDelayMinutes, 'adaptive-follow-up');
  });
  console.log('Prediction agent initialized with adaptive scheduling.');
}

module.exports = initCronJobs;
