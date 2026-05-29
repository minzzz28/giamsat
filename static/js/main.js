// ==========================================================================
// LOGIC ĐIỀU KHIỂN HỆ THỐNG AN NINH (FRONTEND JS)
// ==========================================================================

document.addEventListener('DOMContentLoaded', () => {
    // ---- Đăng ký các biến trạng thái ----
    let activeTab = 'monitoring-tab';
    let sseSource = null;
    let registeredFaces = [];
    let systemStats = { alarm_active: false };
    let audioContext = null;
    
    // ---- Đối tượng DOM chính ----
    const navButtons = document.querySelectorAll('.nav-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    const pageTitle = document.getElementById('page-title');
    const pageSubtitle = document.getElementById('page-subtitle');
    
    // Cài đặt và thống kê nhanh
    const fpsVal = document.getElementById('fps-val');
    const statTodayAlerts = document.getElementById('stat-today-alerts');
    const statTotalAlerts = document.getElementById('stat-total-alerts');
    const switchMonitoring = document.getElementById('switch-monitoring');
    const btnStopAlarm = document.getElementById('btn-stop-alarm');
    const alarmStatusContainer = document.getElementById('alarm-status-container');
    const monitorStatusDot = document.getElementById('monitor-status-dot');
    const monitorStatusText = document.getElementById('monitor-status-text');
    
    // Nhật ký nhanh & Chi tiết
    const recentLogsList = document.getElementById('recent-logs-list');
    const eventsTableBody = document.getElementById('events-table-body');
    const filterButtons = document.querySelectorAll('.filter-btn');
    const btnClearEvents = document.getElementById('btn-clear-events');
    
    // Quản lý khuôn mặt
    const faceNameInput = document.getElementById('face-name');
    const btnCaptureFace = document.getElementById('btn-capture-face');
    const btnUploadTrigger = document.getElementById('btn-upload-trigger');
    const faceFileInput = document.getElementById('face-file-input');
    const facePreviewContainer = document.getElementById('face-preview-container');
    const facePreviewImg = document.getElementById('face-preview-img');
    const btnSubmitFace = document.getElementById('btn-submit-face');
    const facesGrid = document.getElementById('faces-grid');
    let pendingFaceFile = null;
    let isWebcamCaptureMode = false;
    
    // Biểu mẫu cài đặt
    const settingsAlarm = document.getElementById('settings-alarm');
    const settingsConfidence = document.getElementById('settings-confidence');
    const settingsFaceTolerance = document.getElementById('settings-face-tolerance');
    const settingsCooldown = document.getElementById('settings-cooldown');
    const settingsNotify = document.getElementById('settings-notify');
    const settingsZaloPhone = document.getElementById('settings-zalo-phone');
    const settingsZaloApikey = document.getElementById('settings-zalo-apikey');
    const settingsTelegramToken = document.getElementById('settings-telegram-token');
    const settingsTelegramChatid = document.getElementById('settings-telegram-chatid');
    const btnSaveSettings = document.getElementById('btn-save-settings');
    const btnTestZalo = document.getElementById('btn-test-zalo');
    const btnTestTelegram = document.getElementById('btn-test-telegram');
    
    // Sliders Labels
    const valConfidence = document.getElementById('val-confidence');
    const valFaceTolerance = document.getElementById('val-face-tolerance');
    const valCooldown = document.getElementById('val-cooldown');
    
    // Lightbox
    const lightbox = document.getElementById('lightbox');
    const lightboxImg = document.getElementById('lightbox-img');
    const lightboxCaption = document.getElementById('lightbox-caption');
    const closeLightbox = document.getElementById('close-lightbox');

    // ==========================================================================
    // KHỞI CHẠY HỆ THỐNG
    // ==========================================================================
    initTabs();
    initSSE();
    loadStats();
    loadRecentEvents();
    loadSettings();
    loadFaces();
    
    // Vòng lặp lấy thông số camera 2 giây một lần
    setInterval(loadStats, 2000);

    // ==========================================================================
    // QUẢN LÝ ĐIỀU HƯỚNG TABS
    // ==========================================================================
    function initTabs() {
        const tabMeta = {
            'monitoring-tab': { title: 'Giám sát trực tiếp', desc: 'Xem luồng camera trực tuyến và theo dõi các hoạt động thời gian thực' },
            'faces-tab': { title: 'Quản lý người quen', desc: 'Đăng ký và lưu trữ danh sách khuôn mặt thân quen của chủ nhà' },
            'events-tab': { title: 'Nhật ký cảnh báo', desc: 'Xem lại toàn bộ lịch sử phát hiện đột nhập xâm nhập và các đối tượng' },
            'settings-tab': { title: 'Cấu hình hệ thống', desc: 'Tùy chỉnh ngưỡng phát hiện, còi báo động và cấu hình thông báo Zalo/Telegram' }
        };
        
        navButtons.forEach(btn => {
            btn.addEventListener('click', () => {
                const tabId = btn.getAttribute('data-tab');
                activeTab = tabId;
                
                // Đổi nút active
                navButtons.forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                
                // Đổi nội dung tab
                tabContents.forEach(content => content.classList.remove('active'));
                document.getElementById(tabId).classList.add('active');
                
                // Đổi Header
                pageTitle.textContent = tabMeta[tabId].title;
                pageSubtitle.textContent = tabMeta[tabId].desc;
                
                // Hành động theo tab
                if (tabId === 'faces-tab') {
                    loadFaces();
                } else if (tabId === 'events-tab') {
                    loadDetailedEvents();
                }
            });
        });
    }

    // ==========================================================================
    // NHẬN CẢNH BÁO THỜI GIAN THỰC (SSE) VÀ PHÁT BÁO ĐỘNG
    // ==========================================================================
    function initSSE() {
        if (sseSource) {
            sseSource.close();
        }
        
        sseSource = new EventSource('/api/events/stream');
        
        sseSource.onmessage = (event) => {
            const data = JSON.parse(event.data);
            
            // Bỏ qua tin nhắn ping kết nối
            if (data.status === 'connected') return;
            
            // Đẩy vào nhật ký nhanh và danh sách chi tiết
            pushToRecentLogs(data);
            
            // Xử lý báo động đỏ nếu phát hiện NGƯỜI LẠ
            if (data.event_type === 'person_unknown') {
                playWarningAlarm();
                loadStats(); // Đồng bộ trạng thái khẩn cấp lập tức
            }
        };
        
        sseSource.onerror = () => {
            console.warn('[SSE] Mất kết nối. Đang thử kết nối lại tự động...');
        };
    }
    
    // Synthesize âm thanh còi báo động qua Web Audio API chuyên nghiệp
    function playWarningAlarm() {
        try {
            if (!audioContext) {
                audioContext = new (window.AudioContext || window.webkitAudioContext)();
            }
            
            if (audioContext.state === 'suspended') {
                audioContext.resume();
            }
            
            // Tạo 2 hồi bíp kép dồn dập
            const playBeep = (delay, duration, freq) => {
                const osc = audioContext.createOscillator();
                const gain = audioContext.createGain();
                
                osc.connect(gain);
                gain.connect(audioContext.destination);
                
                osc.type = 'sawtooth'; // Tạo sóng răng cưa tiếng đanh
                osc.frequency.setValueAtTime(freq, audioContext.currentTime + delay);
                
                // Điều khiển âm lượng tăng đột ngột rồi tắt dần
                gain.gain.setValueAtTime(0, audioContext.currentTime + delay);
                gain.gain.linearRampToValueAtTime(0.4, audioContext.currentTime + delay + 0.05);
                gain.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + delay + duration);
                
                osc.start(audioContext.currentTime + delay);
                osc.stop(audioContext.currentTime + delay + duration);
            };
            
            // Phát còi báo động kép
            playBeep(0, 0.25, 980);
            playBeep(0.3, 0.25, 980);
            playBeep(0.6, 0.4, 1100);
            
        } catch (e) {
            console.error('[LỖI] Không thể phát âm cảnh báo: ' + e);
        }
    }

    // ==========================================================================
    // THỐNG KÊ & KHỞI CHẠY CAMERA ĐIỀU KHIỂN
    // ==========================================================================
    function loadStats() {
        fetch('/api/events/stats')
            .then(res => res.json())
            .then(data => {
                systemStats = data;
                
                // Đồng bộ chỉ số
                fpsVal.textContent = data.fps.toFixed(1);
                statTodayAlerts.textContent = data.today_count;
                statTotalAlerts.textContent = data.total_count;
                
                // Đồng bộ nút báo động còi
                if (data.alarm_active) {
                    btnStopAlarm.style.display = 'inline-flex';
                    alarmStatusContainer.style.display = 'flex';
                } else {
                    btnStopAlarm.style.display = 'none';
                    alarmStatusContainer.style.display = 'none';
                }
                
                // Đồng bộ camera status sidebar
                const cameraDot = document.getElementById('camera-status-dot');
                const cameraText = document.getElementById('camera-status-text');
                if (data.camera_connected) {
                    cameraDot.className = 'status-dot green animate-pulse';
                    cameraText.textContent = 'Camera: SẴN SÀNG';
                } else {
                    cameraDot.className = 'status-dot red animate-pulse';
                    cameraText.textContent = 'Camera: MẤT KẾT NỐI';
                }
                
                // Đồng bộ switch bật/tắt giám sát
                switchMonitoring.checked = data.monitoring;
                if (data.monitoring) {
                    monitorStatusDot.className = 'status-dot green';
                    monitorStatusText.textContent = 'Bộ phân tích: BẬT';
                } else {
                    monitorStatusDot.className = 'status-dot red';
                    monitorStatusText.textContent = 'Bộ phân tích: TẮT';
                }
            })
            .catch(err => console.error('[LỖI] Đồng bộ thông số thất bại: ' + err));
    }
    
    // Thay đổi trạng thái Giám sát hình ảnh
    switchMonitoring.addEventListener('change', () => {
        const enabled = switchMonitoring.checked;
        fetch('/api/control/monitoring', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ enabled })
        })
        .then(res => res.json())
        .then(data => {
            loadStats();
        })
        .catch(err => console.error('[LỖI] Điều khiển giám sát thất bại: ' + err));
    });
    
    // Tắt còi báo động khẩn cấp
    btnStopAlarm.addEventListener('click', () => {
        fetch('/api/control/alarm-stop', { method: 'POST' })
            .then(res => res.json())
            .then(data => {
                loadStats();
            })
            .catch(err => console.error('[LỖI] Tắt còi báo động thất bại: ' + err));
    });

    // ==========================================================================
    // QUẢN LÝ DANH SÁCH NHẬT KÝ SỰ KIỆN
    // ==========================================================================
    function pushToRecentLogs(event) {
        // Loại bỏ tin nhắn mẫu rỗng
        const emptyState = recentLogsList.querySelector('.empty-state');
        if (emptyState) {
            recentLogsList.innerHTML = '';
        }
        
        const item = document.createElement('div');
        let icon = 'ℹ️';
        let className = 'log-item';
        let text = '';
        
        if (event.event_type === 'person_unknown') {
            icon = '🚨';
            className += ' danger';
            text = `<b>Phát hiện NGƯỜI LẠ</b> (${Math.round(event.confidence * 100)}%)`;
        } else if (event.event_type === 'person_known') {
            icon = '🟢';
            className += ' success';
            text = `Người quen: <b>${event.label}</b> (${Math.round(event.confidence * 100)}%)`;
        } else {
            icon = '🚙';
            className += ' warning';
            text = `Phát hiện vật thể: <b>${event.label}</b> (${Math.round(event.confidence * 100)}%)`;
        }
        
        item.className = className;
        const timePart = event.timestamp.split(' ')[1] || event.timestamp;
        item.innerHTML = `
            <span class="log-time">${timePart}</span>
            <span class="log-icon">${icon}</span>
            <span class="log-text">${text}</span>
        `;
        
        recentLogsList.insertBefore(item, recentLogsList.firstChild);
        
        // Giới hạn hiển thị 15 bản ghi nhanh
        if (recentLogsList.children.length > 15) {
            recentLogsList.removeChild(recentLogsList.lastChild);
        }
    }
    
    function loadRecentEvents() {
        fetch('/api/events?limit=8')
            .then(res => res.json())
            .then(data => {
                if (data.length > 0) {
                    recentLogsList.innerHTML = '';
                    // Đảo ngược để đẩy các sự kiện cũ xuống
                    data.reverse().forEach(pushToRecentLogs);
                }
            });
    }
    
    function loadDetailedEvents() {
        const activeFilter = document.querySelector('.filter-btn.active').getAttribute('data-filter');
        let url = '/api/events?limit=100';
        if (activeFilter !== 'all') {
            url += `&type=${activeFilter}`;
        }
        
        fetch(url)
            .then(res => res.json())
            .then(data => {
                eventsTableBody.innerHTML = '';
                
                if (data.length === 0) {
                    eventsTableBody.innerHTML = `
                        <tr>
                            <td colspan="5" class="text-center" style="padding:40px;">Không tìm thấy bất kỳ sự kiện nào trong bộ lọc này.</td>
                        </tr>
                    `;
                    return;
                }
                
                data.forEach(ev => {
                    const tr = document.createElement('tr');
                    
                    let badgeClass = 'event-badge';
                    let typeText = 'Vật thể';
                    if (ev.event_type === 'person_unknown') {
                        badgeClass += ' unknown';
                        typeText = 'Người lạ đột nhập';
                    } else if (ev.event_type === 'person_known') {
                        badgeClass += ' known';
                        typeText = 'Người quen';
                    } else {
                        badgeClass += ' object';
                        typeText = 'Đối tượng khác';
                    }
                    
                    const imgUrl = `/captures/${ev.image_path}`;
                    
                    tr.innerHTML = `
                        <td>${ev.timestamp}</td>
                        <td><span class="${badgeClass}">${typeText}</span></td>
                        <td><b>${ev.label}</b></td>
                        <td>${Math.round(ev.confidence * 100)}%</td>
                        <td>
                            <img src="${imgUrl}" class="img-thumbnail" alt="Chụp sự kiện" data-path="${imgUrl}" data-label="${ev.label}">
                        </td>
                    `;
                    eventsTableBody.appendChild(tr);
                });
                
                // Tạo sự kiện phóng to ảnh Lightbox khi click thumbnail
                const thumbnails = eventsTableBody.querySelectorAll('.img-thumbnail');
                thumbnails.forEach(thumb => {
                    thumb.addEventListener('click', () => {
                        const path = thumb.getAttribute('data-path');
                        const label = thumb.getAttribute('data-label');
                        lightbox.style.display = 'flex';
                        lightboxImg.src = path;
                        lightboxCaption.textContent = `Hình ảnh sự kiện phát hiện: ${label}`;
                    });
                });
            })
            .catch(err => console.error('[LỖI] Tải nhật ký chi tiết thất bại: ' + err));
    }
    
    // Gắn sự kiện chuyển các nút lọc
    filterButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            filterButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            loadDetailedEvents();
        });
    });
    
    // Xóa sạch lịch sử
    btnClearEvents.addEventListener('click', () => {
        if (confirm('BẠN CÓ CHẮC CHẮN muốn xóa toàn bộ lịch sử cảnh báo cùng các tệp hình ảnh sự kiện? Hành động này không thể hoàn tác!')) {
            fetch('/api/events', { method: 'DELETE' })
                .then(res => res.json())
                .then(data => {
                    alert('Lịch sử đã được dọn dẹp hoàn toàn.');
                    loadStats();
                    loadRecentEvents();
                    loadDetailedEvents();
                })
                .catch(err => console.error('[LỖI] Làm sạch dữ liệu thất bại: ' + err));
        }
    });

    // ==========================================================================
    // QUẢN LÝ HÌNH ẢNH NGƯỜI QUEN (FACE REGISTRY)
    // ==========================================================================
    function loadFaces() {
        fetch('/api/faces')
            .then(res => res.json())
            .then(data => {
                registeredFaces = data;
                facesGrid.innerHTML = '';
                
                if (data.length === 0) {
                    facesGrid.innerHTML = `
                        <div class="empty-state w-100" style="grid-column: 1/-1;">Chưa có khuôn mặt người quen nào được đăng ký. Hãy khai báo ở khung bên cạnh!</div>
                    `;
                    return;
                }
                
                data.forEach(face => {
                    const card = document.createElement('div');
                    card.className = 'face-card';
                    card.innerHTML = `
                        <div class="face-img-frame">
                            <img src="/known_faces/${face.image_path}" alt="${face.name}">
                        </div>
                        <h5>${face.name}</h5>
                        <button class="btn-delete-face" data-id="${face.id}">❌ XÓA BỎ</button>
                    `;
                    
                    // Nút Xóa người quen
                    card.querySelector('.btn-delete-face').addEventListener('click', () => {
                        if (confirm(`Xóa người quen "${face.name}" khỏi danh sách nhận dạng an ninh?`)) {
                            fetch(`/api/faces/${face.id}`, { method: 'DELETE' })
                                .then(res => res.json())
                                .then(result => {
                                    loadFaces();
                                });
                        }
                    });
                    
                    facesGrid.appendChild(card);
                });
            })
            .catch(err => console.error('[LỖI] Không thể tải danh sách người quen: ' + err));
    }
    
    // Tải ảnh chân dung lên từ file máy tính
    btnUploadTrigger.addEventListener('click', () => {
        isWebcamCaptureMode = false;
        faceFileInput.click();
    });
    
    faceFileInput.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            pendingFaceFile = file;
            const reader = new FileReader();
            reader.onload = (event) => {
                facePreviewContainer.style.display = 'block';
                facePreviewImg.src = event.target.result;
            };
            reader.readAsDataURL(file);
        }
    });
    
    // Đăng ký trực tiếp chụp từ Webcam
    btnCaptureFace.addEventListener('click', () => {
        const name = faceNameInput.value.trim();
        if (!name) {
            alert('Vui lòng nhập họ tên người quen trước khi bấm Chụp hình!');
            return;
        }
        
        isWebcamCaptureMode = true;
        // Bắt đầu chụp từ camera
        fetch('/api/faces/capture', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name })
        })
        .then(res => res.json())
        .then(data => {
            if (data.success) {
                alert(data.message);
                faceNameInput.value = '';
                facePreviewContainer.style.display = 'none';
                loadFaces();
            } else {
                alert('Chụp ảnh thất bại: ' + data.message);
            }
        })
        .catch(err => alert('Có lỗi xảy ra: ' + err));
    });
    
    // Gửi ảnh file chân dung đã chọn lên server để đăng ký
    btnSubmitFace.addEventListener('click', () => {
        const name = faceNameInput.value.trim();
        if (!name) {
            alert('Vui lòng nhập họ tên người quen.');
            return;
        }
        
        if (!pendingFaceFile) {
            alert('Chưa chọn ảnh chân dung.');
            return;
        }
        
        const formData = new FormData();
        formData.append('name', name);
        formData.append('file', pendingFaceFile);
        
        btnSubmitFace.disabled = true;
        btnSubmitFace.textContent = 'Đang tải lên và phân tích khuôn mặt...';
        
        fetch('/api/faces', {
            method: 'POST',
            body: formData
        })
        .then(res => res.json())
        .then(data => {
            btnSubmitFace.disabled = false;
            btnSubmitFace.textContent = 'ĐỒNG Ý LƯU NGƯỜI QUEN';
            
            if (data.success) {
                alert(data.message);
                faceNameInput.value = '';
                facePreviewContainer.style.display = 'none';
                pendingFaceFile = null;
                faceFileInput.value = '';
                loadFaces();
            } else {
                alert('Đăng ký thất bại: ' + data.message);
            }
        })
        .catch(err => {
            btnSubmitFace.disabled = false;
            btnSubmitFace.textContent = 'ĐỒNG Ý LƯU NGƯỜI QUEN';
            alert('Có lỗi xảy ra khi tải ảnh lên: ' + err);
        });
    });

    // ==========================================================================
    // CÀI ĐẶT HỆ THỐNG & ĐỒNG BỘ SLIDERS
    // ==========================================================================
    function loadSettings() {
        fetch('/api/settings')
            .then(res => res.json())
            .then(data => {
                // Đọc dữ liệu ra UI
                settingsAlarm.checked = data.alarm_enabled;
                settingsNotify.checked = data.notification_enabled;
                
                settingsConfidence.value = Math.round(data.confidence * 100);
                valConfidence.textContent = `${settingsConfidence.value}%`;
                
                settingsFaceTolerance.value = data.face_tolerance;
                valFaceTolerance.textContent = data.face_tolerance.toFixed(2);
                
                settingsCooldown.value = data.alert_cooldown;
                valCooldown.textContent = `${data.alert_cooldown}s`;
                
                settingsZaloPhone.value = data.zalo_phone || '';
                settingsZaloApikey.value = data.zalo_api_key || '';
                settingsTelegramToken.value = data.telegram_token || '';
                settingsTelegramChatid.value = data.telegram_chat_id || '';
            })
            .catch(err => console.error('[LỖI] Đọc cài đặt hệ thống thất bại: ' + err));
    }
    
    // Lắng nghe thay đổi của Sliders và cập nhật text
    settingsConfidence.addEventListener('input', () => {
        valConfidence.textContent = `${settingsConfidence.value}%`;
    });
    
    settingsFaceTolerance.addEventListener('input', () => {
        valFaceTolerance.textContent = parseFloat(settingsFaceTolerance.value).toFixed(2);
    });
    
    settingsCooldown.addEventListener('input', () => {
        valCooldown.textContent = `${settingsCooldown.value}s`;
    });
    
    // Lưu cài đặt hệ thống
    btnSaveSettings.addEventListener('click', () => {
        const payload = {
            alarm_enabled: settingsAlarm.checked,
            notification_enabled: settingsNotify.checked,
            confidence: parseFloat(settingsConfidence.value) / 100,
            face_tolerance: parseFloat(settingsFaceTolerance.value),
            alert_cooldown: parseInt(settingsCooldown.value),
            zalo_phone: settingsZaloPhone.value.trim(),
            zalo_api_key: settingsZaloApikey.value.trim(),
            telegram_token: settingsTelegramToken.value.trim(),
            telegram_chat_id: settingsTelegramChatid.value.trim()
        };
        
        btnSaveSettings.disabled = true;
        btnSaveSettings.textContent = 'ĐANG LƯU THIẾT LẬP...';
        
        fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
        .then(res => res.json())
        .then(data => {
            btnSaveSettings.disabled = false;
            btnSaveSettings.textContent = '💾 LƯU TOÀN BỘ CẤU HÌNH HỆ THỐNG';
            if (data.success) {
                alert('Hệ thống: Đã cập nhật và lưu trữ toàn bộ các thiết lập thành công!');
                loadStats();
            }
        })
        .catch(err => {
            btnSaveSettings.disabled = false;
            btnSaveSettings.textContent = '💾 LƯU TOÀN BỘ CẤU HÌNH HỆ THỐNG';
            alert('Lỗi khi lưu cài đặt: ' + err);
        });
    });
    
    // Gửi tin nhắn thử nghiệm Zalo
    btnTestZalo.addEventListener('click', () => {
        btnTestZalo.disabled = true;
        btnTestZalo.textContent = 'Đang gửi...';
        
        fetch('/api/settings/test-zalo', { method: 'POST' })
            .then(res => res.json())
            .then(data => {
                btnTestZalo.disabled = false;
                btnTestZalo.textContent = '⚡ GỬI THỬ TIN NHẮN ZALO';
                alert(data.message);
            })
            .catch(err => {
                btnTestZalo.disabled = false;
                btnTestZalo.textContent = '⚡ GỬI THỬ TIN NHẮN ZALO';
                alert('Lỗi khi thử nghiệm Zalo: ' + err);
            });
    });
    
    // Gửi tin nhắn thử nghiệm Telegram
    btnTestTelegram.addEventListener('click', () => {
        btnTestTelegram.disabled = true;
        btnTestTelegram.textContent = 'Đang gửi...';
        
        fetch('/api/settings/test-telegram', { method: 'POST' })
            .then(res => res.json())
            .then(data => {
                btnTestTelegram.disabled = false;
                btnTestTelegram.textContent = '⚡ GỬI THỬ TIN NHẮN TELEGRAM';
                alert(data.message);
            })
            .catch(err => {
                btnTestTelegram.disabled = false;
                btnTestTelegram.textContent = '⚡ GỬI THỬ TIN NHẮN TELEGRAM';
                alert('Lỗi khi thử nghiệm Telegram: ' + err);
            });
    });

    // ==========================================================================
    // XỬ LÝ LIGHTBOX PHÓNG TO HÌNH ẢNH SỰ KIỆN
    // ==========================================================================
    closeLightbox.addEventListener('click', () => {
        lightbox.style.display = 'none';
    });
    
    lightbox.addEventListener('click', (e) => {
        if (e.target === lightbox) {
            lightbox.style.display = 'none';
        }
    });
});
