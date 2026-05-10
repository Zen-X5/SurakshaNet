const axios = require("axios");
const { getIncidentsCollection, getPredictionsCollection, getChatHistoryCollection } = require("../config/db");

// Simple Round Robin for Gemini Keys
const geminiKeys = [
  process.env.GEMINI_KEY_1,
  process.env.GEMINI_KEY_2,
  process.env.GEMINI_KEY_3,
  process.env.GEMINI_KEY_4,
  process.env.GEMINI_KEY_5,
  process.env.GEMINI_KEY_6,
  process.env.GEMINI_KEY_7,
  process.env.GEMINI_KEY_8,
  process.env.GEMINI_KEY_9,
  process.env.GEMINI_KEY_10,
  process.env.GEMINI_KEY_11,
  process.env.GEMINI_KEY_12,
  process.env.GEMINI_KEY_13,
  process.env.GEMINI_KEY_14,
  process.env.GEMINI_KEY_15,
].filter(Boolean);

let keyIndex = 0;

const askChatbot = async (req, res, next) => {
  try {
    const { question, sessionId = "default-session" } = req.body;
    if (!question) {
      return res.status(400).json({ error: "Question is required" });
    }

    const incidentsCollection = getIncidentsCollection();
    const predictionsCollection = getPredictionsCollection();
    const historyCollection = getChatHistoryCollection();

    // 1. Fetch recent data
    const recentIncidents = await incidentsCollection.find({}).sort({ timestamp: -1 }).limit(10).toArray();
    const recentPredictions = await predictionsCollection.find({}).sort({ timestamp: -1 }).limit(10).toArray();

    // 2. Fetch Chat Memory
    const chatHistory = await historyCollection.find({ sessionId }).sort({ timestamp: -1 }).limit(6).toArray();
    const sortedHistory = chatHistory.reverse();

    const contextPrompt = `
      You are SurakshaBot, an AI assistant for SurakshaNet.
      Answer based ONLY on this data:
      Incidents: ${JSON.stringify(recentIncidents.map(i => ({ type: i.type, status: i.status, location: i.location?.address, severity: i.severity, description: i.description })))}
      Predictions: ${JSON.stringify(recentPredictions.map(p => ({ type: p.type, location: p.location?.address, severity: p.severity, confidence: p.confidence_score })))}
    `;

    // 3. Robust Direct REST API Call with Multi-Key Fallback
    let responseText = null;
    let attempts = 0;
    const maxAttempts = Math.min(geminiKeys.length, 10); 

    while (!responseText && attempts < maxAttempts) {
      const currentKey = geminiKeys[keyIndex];
      keyIndex = (keyIndex + 1) % geminiKeys.length;
      attempts++;

      try {
        const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key=${currentKey}`;
        const payload = {
          contents: [
            { role: "user", parts: [{ text: contextPrompt }] },
            ...sortedHistory.map(h => ({
              role: h.role === "bot" ? "model" : "user",
              parts: [{ text: h.content }]
            })),
            { role: "user", parts: [{ text: question }] }
          ]
        };

        const response = await axios.post(url, payload, { timeout: 10000 });
        
        if (response.data?.candidates?.[0]?.content?.parts?.[0]?.text) {
          responseText = response.data.candidates[0].content.parts[0].text;
        }
      } catch (error) {
        const status = error.response?.status || "Unknown";
        console.warn(`Attempt ${attempts} (Key Index ${keyIndex-1}) failed with status ${status}.`);
        if (attempts === maxAttempts) {
          throw new Error("All keys failed. Please check your Gemini API keys/quotas.");
        }
      }
    }

    // 4. Store memory
    await historyCollection.insertMany([
      { sessionId, role: "user", content: question, timestamp: new Date() },
      { sessionId, role: "bot", content: responseText, timestamp: new Date() }
    ]);

    res.json({ answer: responseText });
  } catch (error) {
    console.error("Chatbot REST Final Error:", error.message);
    res.status(500).json({ error: "AI service unavailable.", details: error.message });
  }
};

module.exports = {
  askChatbot,
};
