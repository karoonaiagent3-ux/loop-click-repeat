# สิ่งที่เจ้าของบัญชีต้องทำเอง (ครั้งเดียว)

ทุกข้อด้านล่างต้องใช้การลงชื่อเข้าใช้หรือการให้สิทธิ์ของเจ้าของ ระบบเดาหรือทำแทนไม่ได้

## A. ปลายทางของแบรนด์ (ต้องเป็นบัญชีของ Loop Click Repeat เท่านั้น)
1. ✅ YouTube: https://www.youtube.com/@LoopClickRepeat → Channel ID `UCXPMUbnnRzc8qZWya2tVY9A` ชื่อ "Loop Click Repeat" (อ่านจากหน้า channel แล้ว; ระบบจะเทียบกับ token อีกครั้งก่อนโพสต์)
   - หมายเหตุ: YouTube ที่เชื่อมกับ Make ตอนนี้คือช่อง "ชนะก่อนรบ" ระบบจะไม่โพสต์ลงช่องนั้น
2. ✅ Facebook: https://www.facebook.com/LoopClickRepeat/ ชื่อ "Loop Click Repeat" → Page ID `1504511719416838` (ยืนยันจาก Graph API `/me/accounts` แล้ว 2026-12-16 มีสิทธิ์ CREATE_CONTENT, MANAGE)
3. ✅ รูปโปรไฟล์/ปก Facebook ตั้งแล้ว (เห็นจากหน้า Page)

## B. GitHub (ตัวรันบนคลาวด์ ฟรี)
4. สร้าง repo **public** ชื่อ `loop-click-repeat` (public = นาทีรันฟรีไม่จำกัดบน runner มาตรฐาน; private ได้แค่ ~2,000 นาที/เดือน ไม่พอเรนเดอร์)
   - โค้ดเปิดเผยได้ ไม่มีความลับในโค้ด คลิปและพรีวิวเก็บใน Google Drive ส่วนตัว ไม่ขึ้น GitHub
   - ✅ สร้างแล้ว: `karoonaiagent3-ux/loop-click-repeat` (private ไว้ก่อน) ต้องเปลี่ยนเป็น public ก่อนเปิดรายวัน ถ้าจะให้เรนเดอร์ฟรี
   - ✅ โค้ดทั้งหมดอัปโหลดผ่านหน้าเว็บ GitHub แล้ว (ไม่ต้องเปิดสิทธิ์ Claude GitHub App ก็ได้)
5. ใส่ GitHub Secrets ตามรายการในข้อ F

## C. Google Cloud (Gmail + Drive + YouTube API) ฟรี
6. สร้าง Google Cloud project ใหม่ เปิด API: Gmail API, Google Drive API, YouTube Data API v3
7. OAuth consent screen แบบ External แล้วกด **Publish app (In production)** — ถ้าค้างไว้ที่ Testing, refresh token จะหมดอายุทุก 7 วัน
8. สร้าง OAuth client (Desktop app) แล้วลงชื่อเข้าใช้ 2 ครั้งเพื่อออก refresh token:
   - บัญชีผู้ส่งอีเมล (กล่องอีเมลอนุมัติของเจ้าของ): scope `gmail.send`, `gmail.readonly`, `drive.file`
   - บัญชีเจ้าของช่อง YouTube Loop Click Repeat: scope `youtube.upload`, `youtube.readonly`
9. ส่งคำขอ **YouTube API Audit** (ฟอร์ม YouTube API Services audit & quota extension) — ถ้ายังไม่ผ่าน audit วิดีโอที่อัปโหลดผ่าน API จะถูกล็อกเป็น private และตั้งเวลาเผยแพร่สาธารณะไม่ได้ (blocker หลักของ YouTube)
10. ใน Google Cloud Billing: **ไม่ต้องเปิด billing** (API ทั้งหมดใช้โควตาฟรี) จึงไม่มีการอัปเกรดอัตโนมัติ

## D. Meta (Facebook Reels API) ฟรี
11. ✅ App **LCR Publisher** (App ID `29879361714991018`, use case "จัดการทุกอย่างบนเพจของคุณ", โหมด Development) เพิ่มสิทธิ์ `pages_manage_posts`, `pages_read_engagement` ใน use case แล้ว
12. ✅ Graph API Explorer ออก user token พร้อม 3 สิทธิ์แล้ว (`pages_show_list`, `pages_read_engagement`, `pages_manage_posts`) ขั้นที่เหลือให้ token ไม่หมดอายุ (เจ้าของทำเอง เพราะต้องคัดลอก token):
    1. ใน Explorer กดไอคอน (i) หน้าช่อง token → "เปิดในเครื่องมือโทเค็นการเข้าถึง" → กด **ขยายโทเค็นการเข้าถึง (Extend Access Token)** → คัดลอก token อายุยาวที่ได้
    2. กลับไป Explorer วาง token อายุยาวในช่องโทเค็น แล้วส่งคำขอ `me/accounts?fields=id,name,access_token`
    3. คัดลอก `access_token` ของ Page Loop Click Repeat (id 1504511719416838) ไปใส่ GitHub Secret `FB_PAGE_TOKEN`
    4. Page token ที่ได้จาก user token อายุยาวจะ **ไม่หมดอายุ** (ตรวจได้ใน Access Token Debugger: Expires = Never) ระบบเช็กทุกวันก่อน 11:10 ด้วยคำสั่ง `health`
    - ใช้กับ Page ของตัวเองได้ในโหมด Development; ถ้าเปลี่ยนรหัสผ่าน Facebook หรือถอดสิทธิ์แอป token จะใช้ไม่ได้ ต้องออกใหม่

## E. Google Drive
13. ไม่ต้องทำเอง: รัน workflow `bootstrap` ครั้งเดียว ระบบสร้างโฟลเดอร์ส่วนตัว `LCR-pipeline` + ไฟล์คิว `lcr_state.json` ด้วย token ของมันเอง (scope `drive.file` เข้าถึงได้เฉพาะไฟล์ที่ระบบสร้าง) แล้วพิมพ์ ID ให้ใส่เป็น secret

## F. GitHub Secrets / Variables
| ชื่อ | ค่า |
|---|---|
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | จากข้อ 8 |
| `GOOGLE_REFRESH_TOKEN_MAIL`, `GOOGLE_REFRESH_TOKEN_YOUTUBE` | จากข้อ 8 |
| `FB_PAGE_TOKEN` | จากข้อ 12 |
| `LCR_YOUTUBE_CHANNEL_ID`, `LCR_FACEBOOK_PAGE_ID` | จากข้อ 1-2 |
| `LCR_APPROVER_EMAIL`, `LCR_SENDER_EMAIL` | อีเมลอนุมัติของเจ้าของ ทั้งคู่ (ผู้อนุมัติ = กล่องผู้ส่ง ตามที่เจ้าของแจ้ง) |
| `LCR_GDRIVE_STATE_FILE_ID`, `LCR_GDRIVE_PREVIEW_FOLDER_ID` | จาก `bootstrap` (ข้อ 13) |
| Variable `LCR_MODE` | `private` จนกว่าจะผ่านทุกด่าน แล้วจึงเปลี่ยนเป็น `live` |
| Variable `LCR_ENABLED` | ยังไม่ตั้ง = ตารางรายวันปิดอยู่ (รันมือได้) ตั้งเป็น `true` เมื่อผ่านทุกด่าน |

## ด่านก่อนเปิดโหมดจริง (ระบบตรวจเองหลังได้สิทธิ์ครบ)
- [ ] ชื่อ + ID ปลายทางตรงกับที่ token รายงาน (โค้ดบล็อกการโพสต์ถ้าไม่ตรง)
- [ ] เรนเดอร์บน GitHub Actions จริง 3 คลิปภายในเวลา และ QC ผ่าน
- [ ] อีเมล 11:10 ถึงผู้อนุมัติ เปิดพรีวิวบนมือถือได้
- [ ] ตอบ APPROVE บางคลิป / ตอบซ้ำ / ตอบกำกวม ระบบทำงานตามที่ออกแบบ
- [ ] อัปโหลด YouTube private + Facebook DRAFT สำเร็จ ยืนยันสถานะจากแพลตฟอร์ม
- [ ] ทดสอบปลายทางหนึ่งล้ม แล้ว retry เฉพาะปลายทางนั้น
- [ ] ลบไฟล์ใน Drive หลังยืนยันครบ และตรวจว่าลบแล้วจริง
- [ ] วัดความคลาดเคลื่อนเวลา native schedule ของทั้งสองแพลตฟอร์ม
- [ ] YouTube audit ผ่าน (ไม่งั้นเผยแพร่สาธารณะบน YouTube ไม่ได้)
- [ ] คลังกลไกใหญ่พอสำหรับคลิปไม่ซ้ำต่อเนื่อง (ตอนนี้พอ ~7 วัน)
