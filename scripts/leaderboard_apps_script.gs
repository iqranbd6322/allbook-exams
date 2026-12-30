/**
 * AllBook.bd — Free Daily Live Exam Leaderboard Backend (Google Apps Script + Google Sheets)
 *
 * Setup (takes 2 minutes, 100% free):
 * 1. Create a new Google Sheet (e.g. "AllBook Live Exam Leaderboard").
 * 2. Go to Extensions -> Apps Script.
 * 3. Delete any default code and paste this entire file.
 * 4. Click Deploy -> New deployment -> Select type: Web app.
 *    - Execute as: Me
 *    - Who has access: Anyone
 * 5. Copy the Web App URL (ends with /exec) and add it as a GitHub Secret:
 *    Name: LEADERBOARD_API_URL
 */

const SHEET_NAME = "Scores";

function getOrCreateSheet() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  let sheet = ss.getSheetByName(SHEET_NAME);
  if (!sheet) {
    sheet = ss.insertSheet(SHEET_NAME);
    sheet.appendRow([
      "timestamp",
      "examId",
      "name",
      "district",
      "score",
      "correct",
      "wrong",
      "total",
      "timeSec"
    ]);
    sheet.setFrozenRows(1);
  }
  return sheet;
}

function jsonOutput(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function getRankedList(sheet, examId) {
  const data = sheet.getDataRange().getValues();
  const rows = [];
  for (let i = 1; i < data.length; i++) {
    const row = data[i];
    if (String(row[1]) === String(examId)) {
      rows.push({
        timestamp: row[0],
        examId: String(row[1]),
        name: String(row[2] || "অজ্ঞাত পরীক্ষার্থী").slice(0, 40),
        district: String(row[3] || "বাংলাদেশ").slice(0, 30),
        score: Number(row[4] || 0),
        correct: Number(row[5] || 0),
        wrong: Number(row[6] || 0),
        total: Number(row[7] || 0),
        timeSec: Number(row[8] || 0)
      });
    }
  }
  // Sort by highest score first, then fastest completion time
  rows.sort(function(a, b) {
    if (b.score !== a.score) return b.score - a.score;
    return a.timeSec - b.timeSec;
  });
  return rows;
}

function doGet(e) {
  try {
    const examId = (e && e.parameter && e.parameter.examId) ? String(e.parameter.examId).trim() : "";
    if (!examId) {
      return jsonOutput({ ok: false, error: "Missing examId" });
    }
    const sheet = getOrCreateSheet();
    const ranked = getRankedList(sheet, examId);
    return jsonOutput({
      ok: true,
      examId: examId,
      totalParticipants: ranked.length,
      top: ranked.slice(0, 30)
    });
  } catch (err) {
    return jsonOutput({ ok: false, error: String(err) });
  }
}

function doPost(e) {
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(10000);
    const body = JSON.parse(e.postData.contents || "{}");
    const examId = String(body.examId || "").trim().slice(0, 60);
    const name = String(body.name || "অজ্ঞাত পরীক্ষার্থী").trim().slice(0, 40);
    const district = String(body.district || "বাংলাদেশ").trim().slice(0, 30);
    const score = Number(body.score || 0);
    const correct = Number(body.correct || 0);
    const wrong = Number(body.wrong || 0);
    const total = Number(body.total || 0);
    const timeSec = Math.max(1, Number(body.timeSec || 0));

    if (!examId || !name) {
      return jsonOutput({ ok: false, error: "examId and name are required" });
    }

    const sheet = getOrCreateSheet();
    const ts = new Date().toISOString();
    sheet.appendRow([ts, examId, name, district, score, correct, wrong, total, timeSec]);

    const ranked = getRankedList(sheet, examId);
    let myRank = ranked.length;
    for (let i = 0; i < ranked.length; i++) {
      if (ranked[i].timestamp === ts && ranked[i].name === name) {
        myRank = i + 1;
        break;
      }
    }

    return jsonOutput({
      ok: true,
      examId: examId,
      rank: myRank,
      totalParticipants: ranked.length,
      top: ranked.slice(0, 30)
    });
  } catch (err) {
    return jsonOutput({ ok: false, error: String(err) });
  } finally {
    lock.releaseLock();
  }
}
