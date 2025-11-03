const WebSocket = require('ws');
const { WebSocketServer } = WebSocket;
const fetch = (...args) => import('node-fetch').then(({ default: fetch }) => fetch(...args));
const { Client } = require('pg');

const dbClient = new Client({
  user: 'ghostadmin',
  host: '64.23.149.214',
  database: 'ghostboarddb',
  password: 'cferw777',
  port: 5432,
});

const ONESIGNAL_APP_ID = '1e0e45fe-ffb1-442c-909e-d7c8a898789e';
const ONESIGNAL_API_KEY = 'os_v2_app_dyhel7x7wfcczee627ekrgdytznumsgegiseptvehmovwujfcuaepibh5onhe3fifdu754jbbxqcyt2kvtxafdbqsa65qjsomctoelq';

// Function to send notification to a specific segment
async function sendPushNotification(segment, title, content) {
  const payload = {
    app_id: ONESIGNAL_APP_ID,
    included_segments: [segment], // e.g., 'Active Users' or your custom segment
    headings: { en: title },
    contents: { en: content },
    priority: 10,
    ios_priority: 10,
    ttl: 60,
    android_group: 'ghost_chat',
    ios_thread_id: 'ghost_chat'
  };

  try {
    const response = await fetch('https://api.onesignal.com/notifications?c=push', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Basic ${ONESIGNAL_API_KEY}`,
      },
      body: JSON.stringify(payload),
    });

    const data = await response.json();

    if (!response.ok) {
      console.error('Error sending notification:', data.errors || data);
    } else {
      console.log('Notification sent successfully:', data.id);
    }
  } catch (error) {
    console.error('Fetch error:', error.message);
  }
}

async function startServer() {
  try {
    await dbClient.connect();
    console.log('Connected to PostgreSQL');

    const wss = new WebSocketServer({ port: 3001 });
    let clients = new Map();

    console.log('🚀 GhostChat WebSocket running on port 3001');

    wss.on('connection', async (ws, req) => {
      const params = new URLSearchParams(req.url.replace('/?', ''));
      const userId = params.get('user_id');
    
      if (!userId) {
        ws.close();
        return;
      }
    
      const res = await dbClient.query(
        `SELECT id, chat_ban, chat_restrict_until, sub_type, is_chat_admin, name FROM users WHERE id = $1`,
        [userId]
      );
    
      if (res.rows.length === 0 || res.rows[0].chat_ban) {
        ws.send(JSON.stringify({ type: 'error', message: 'Access denied.' }));
        ws.close();
        return;
      }
    
      clients.set(userId, ws);
      console.log(`✅ User ${userId} connected`);
    
      // 🔹 Send last 50 messages to this user
      try {
        const recentMessages = await dbClient.query(
          `SELECT cm.id, cm.user_id, cm.content, cm.created_at, cm.likes, cm.dislikes, cm.img, cm.reply_to, u.name, u.pfpic, u.sub_type, u.premium, u.is_chat_admin 
           FROM chat_messages cm
           JOIN users u ON cm.user_id = u.id
           ORDER BY cm.created_at DESC
           LIMIT 100`
        );
        ws.send(JSON.stringify({
          type: 'recent_messages',
          messages: recentMessages.rows.reverse() // reverse to oldest → newest
        }));
      } catch (err) {
        console.error("Error fetching recent messages:", err);
      }
    
      // 🔹 Broadcast updated online count to everyone
      broadcast({ type: 'users_online', count: clients.size });
    
      ws.on('message', async (msg) => {
        try {
          const data = JSON.parse(msg);
    
          if (data.type === 'message') {
            if (
              res.rows[0].chat_restrict_until &&
              new Date(res.rows[0].chat_restrict_until) > new Date()
            ) {
              ws.send(JSON.stringify({ type: 'error', message: 'You are restricted from sending messages.' }));
              return;
            }
    
            const insert = await dbClient.query(
              `INSERT INTO chat_messages (user_id, content, reply_to, img) VALUES ($1, $2, $3, $4) RETURNING *`,
              [userId, data.content, data.reply_to || null, data.img]
            );
    
            // Fetch user info for the message
            const fullMessage = await dbClient.query(
              `SELECT cm.id, cm.user_id, cm.content, cm.created_at, cm.likes, cm.dislikes, cm.img, cm.reply_to, u.name, u.pfpic, u.sub_type, u.premium, u.is_chat_admin 
               FROM chat_messages cm
               JOIN users u ON cm.user_id = u.id
               WHERE cm.id = $1`,
              [insert.rows[0].id]
            );

            if (
              res.rows[0].is_chat_admin === true &&
              /(^|\s)@everyone(\s|$)/i.test(data.content)
            ) {
              await sendPushNotification(
                'Premium-Users',
                `GhostBoard Chat: Message from ${res.rows[0].name}`,
                data.content
              );
            }
    
            broadcast({ type: 'message', message: fullMessage.rows[0] });
          }
    
          if (data.type === 'like' || data.type === 'dislike') {
            // Get the username of the current user
            const userRes = await dbClient.query(`SELECT username FROM users WHERE id = $1`, [userId]);
            const username = userRes.rows[0]?.username;
            if (!username) return;
          
            const messageRes = await dbClient.query(
              `SELECT likes, dislikes FROM chat_messages WHERE id = $1`,
              [data.message_id]
            );
          
            if (messageRes.rows.length === 0) return;
          
            let likesArr = messageRes.rows[0].likes || [];
            let dislikesArr = messageRes.rows[0].dislikes || [];
          
            if (data.type === 'like') {
              if (likesArr.includes(username)) {
                // Remove like (toggle off)
                likesArr = likesArr.filter(u => u !== username);
              } else {
                // Add like and remove dislike if exists
                likesArr.push(username);
                dislikesArr = dislikesArr.filter(u => u !== username);
              }
            }
          
            if (data.type === 'dislike') {
              if (dislikesArr.includes(username)) {
                // Remove dislike (toggle off)
                dislikesArr = dislikesArr.filter(u => u !== username);
              } else {
                // Add dislike and remove like if exists
                dislikesArr.push(username);
                likesArr = likesArr.filter(u => u !== username);
              }
            }
          
            await dbClient.query(
              `UPDATE chat_messages SET likes = $1, dislikes = $2 WHERE id = $3`,
              [likesArr, dislikesArr, data.message_id]
            );
          
            broadcast({
              type: data.type,
              message_id: data.message_id,
              likes: likesArr,
              dislikes: dislikesArr
            });
          }
          
    
          if (data.type === 'report') {
            await dbClient.query(
              `UPDATE chat_messages SET reports = array_append(reports, $1) WHERE id = $2`,
              [userId, data.message_id]
            );
            broadcast({ type: 'report', message_id: data.message_id, reported_by: userId });
          }
    
        } catch (err) {
          console.error(err);
        }
      });
    
      ws.on('close', () => {
        clients.delete(userId);
        console.log(`❌ User ${userId} disconnected`);
    
        // 🔹 Broadcast updated online count
        broadcast({ type: 'users_online', count: clients.size });
      });
    });

    function broadcast(msg) {
      const strMsg = JSON.stringify(msg);
      for (let ws of clients.values()) {
        ws.send(strMsg);
      }
    }

  } catch (err) {
    console.error('Database connection error:', err);
  }
}

startServer();