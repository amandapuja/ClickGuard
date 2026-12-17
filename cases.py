# Lima stimulus nonaktif (teks saja, tidak ada tautan aktif). Label hanya untuk simulasi.
CASES = [
 {"case_id":"SIM-01","stimulus":"portal-kampus-bantuan[.]example — periksa akun","true_label":"Phishing","pattern":"Domain menyerupai merek",
  "explanation":"Nama domain meniru layanan kampus (\"portal-kampus-bantuan\") padahal bukan domain resmi, lalu mengajak Anda memeriksa akun. Periksa domain utama di ujung alamat, bukan kata-kata di depannya."},
 {"case_id":"SIM-02","stimulus":"login[.]akses[.]layanan[.]example — masuk akun","true_label":"Phishing","pattern":"Banyak subdomain",
  "explanation":"Tiga lapis subdomain (login, akses, layanan) membuat alamat tampak resmi, padahal domain sebenarnya hanya bagian paling kanan sebelum akhiran. Subdomain yang menumpuk adalah tanda waspada."},
 {"case_id":"SIM-03","stimulus":"verifikasi[.]example — pesan mendesak","true_label":"Phishing","pattern":"Ajakan verifikasi mendesak",
  "explanation":"Pesan yang menekan Anda untuk segera memverifikasi adalah taktik klasik phishing. Penyedia layanan sungguhan jarang meminta tindakan instan lewat tautan."},
 {"case_id":"SIM-04","stimulus":"kampus[.]example — jadwal akademik","true_label":"Legitimate","pattern":"Portal kampus resmi",
  "explanation":"Domain singkat, tanpa subdomain berlapis, dan isinya informasi biasa (jadwal akademik) tanpa meminta kata sandi. Ciri-ciri ini sesuai tautan yang wajar."},
 {"case_id":"SIM-05","stimulus":"informasi[.]example — panduan publik","true_label":"Legitimate","pattern":"Tautan informasi publik",
  "explanation":"Tautan informasi publik yang tidak meminta data pribadi maupun tindakan mendesak. Tetap biasakan memeriksa domain sebelum membuka tautan apa pun."},
]
CASE_BY_ID = {c["case_id"]: c for c in CASES}
