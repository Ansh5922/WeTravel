const express = require('express');
const chatController = require('../controllers/chat.controller');
const { protect } = require('../middleware/auth.middleware');

/**
 * Chat Routes — WeTravel Backend
 * Layer: Routes
 * All endpoints require JWT authentication.
 */

const router = express.Router({ mergeParams: true }); // mergeParams to access :tripId
router.use(protect);

// Message history (paginated, ?before=<ISO timestamp> for cursor pagination)
router.get('/messages', chatController.getMessages);

// ImageKit direct-upload auth token
router.get('/imagekit-auth', chatController.getImageKitAuth);

// Confirm image upload and persist message
router.post('/image', chatController.confirmImageMessage);

// Polls
router.post('/polls', chatController.createPoll);
router.get('/polls', chatController.getPolls);
router.post('/polls/:pollId/vote', chatController.castVote);
router.delete('/polls/:pollId/vote', chatController.removeVote);
router.patch('/polls/:pollId/close', chatController.closePoll);
router.patch('/polls/:pollId',       chatController.updatePoll);
router.delete('/polls/:pollId',      chatController.deletePoll);

module.exports = router;
