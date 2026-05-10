const { getPredictionsCollection } = require('../config/db');

const predictionController = {
  getPredictions: async (req, res, next) => {
    try {
      const predictionsCollection = getPredictionsCollection();
      // Fetch all valid predictions (expired ones are auto-deleted by MongoDB TTL)
      const predictions = await predictionsCollection.find({}).toArray();
      res.json(predictions);
    } catch (error) {
      console.error('Error fetching predictions from DB:', error);
      res.status(500).json({ error: 'Failed to fetch AI predictions' });
    }
  }
};

module.exports = predictionController;
