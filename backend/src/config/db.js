const { MongoClient } = require("mongodb");
const env = require("./env");

let mongoClient;
let incidentsCollection;
let ngosCollection;
let ngoRequestsCollection;
let ngoSessionsCollection;
let floodSensorsCollection;
let predictionsCollection;
let predictionRunLogsCollection;
let chatHistoryCollection;

async function connectToDatabase() {
  mongoClient = new MongoClient(env.mongoUrl);
  await mongoClient.connect();

  const db = mongoClient.db(env.dbName);
  incidentsCollection = db.collection("incidents");
  ngosCollection = db.collection("ngos");
  ngoRequestsCollection = db.collection("ngo_requests");
  ngoSessionsCollection = db.collection("ngo_sessions");
  floodSensorsCollection = db.collection("flood_sensors");
  predictionsCollection = db.collection("predictions");
  predictionRunLogsCollection = db.collection("prediction_run_logs");
  chatHistoryCollection = db.collection("chat_history");

  await incidentsCollection.createIndex({ id: 1 }, { unique: true });
  await incidentsCollection.createIndex({ timestamp: -1 });
  await ngosCollection.createIndex({ id: 1 }, { unique: true });
  await ngosCollection.createIndex({ name: 1 }, { unique: true });
  await ngoRequestsCollection.createIndex({ id: 1 }, { unique: true });
  await ngoRequestsCollection.createIndex({ status: 1, createdAt: -1 });
  await ngoSessionsCollection.createIndex({ token: 1 }, { unique: true });
  await ngoSessionsCollection.createIndex({ ngoId: 1, createdAt: -1 });
  await floodSensorsCollection.createIndex({ sensorId: 1 }, { unique: true });
  await floodSensorsCollection.createIndex({ status: 1, createdAt: -1 });
  
  // TTL Index: Deletes the document automatically when the current time reaches 'expiresAt'
  await predictionsCollection.createIndex({ expiresAt: 1 }, { expireAfterSeconds: 0 });
  await predictionRunLogsCollection.createIndex({ runId: 1 }, { unique: true });
  await predictionRunLogsCollection.createIndex({ createdAt: -1 });
  await chatHistoryCollection.createIndex({ sessionId: 1, timestamp: 1 });

  return {
    db,
    incidentsCollection,
    ngosCollection,
    ngoRequestsCollection,
    ngoSessionsCollection,
    floodSensorsCollection,
    predictionsCollection,
    predictionRunLogsCollection,
  };
}

function getIncidentsCollection() {
  if (!incidentsCollection) {
    throw new Error("Database is not connected. Call connectToDatabase first.");
  }

  return incidentsCollection;
}

function getNgosCollection() {
  if (!ngosCollection) {
    throw new Error("Database is not connected. Call connectToDatabase first.");
  }

  return ngosCollection;
}

function getNgoRequestsCollection() {
  if (!ngoRequestsCollection) {
    throw new Error("Database is not connected. Call connectToDatabase first.");
  }

  return ngoRequestsCollection;
}

function getNgoSessionsCollection() {
  if (!ngoSessionsCollection) {
    throw new Error("Database is not connected. Call connectToDatabase first.");
  }

  return ngoSessionsCollection;
}

function getFloodSensorsCollection() {
  if (!floodSensorsCollection) {
    throw new Error("Database is not connected. Call connectToDatabase first.");
  }

  return floodSensorsCollection;
}

function getPredictionsCollection() {
  if (!predictionsCollection) {
    throw new Error("Database is not connected. Call connectToDatabase first.");
  }
  return predictionsCollection;
}

function getPredictionRunLogsCollection() {
  if (!predictionRunLogsCollection) {
    throw new Error("Database is not connected. Call connectToDatabase first.");
  }
  return predictionRunLogsCollection;
}

function getChatHistoryCollection() {
  if (!chatHistoryCollection) {
    throw new Error("Database is not connected. Call connectToDatabase first.");
  }
  return chatHistoryCollection;
}

async function closeDatabase() {
  if (mongoClient) {
    await mongoClient.close();
  }
}

module.exports = {
  connectToDatabase,
  getIncidentsCollection,
  getNgosCollection,
  getNgoRequestsCollection,
  getNgoSessionsCollection,
  getFloodSensorsCollection,
  getPredictionsCollection,
  getPredictionRunLogsCollection,
  getChatHistoryCollection,
  closeDatabase,
};
