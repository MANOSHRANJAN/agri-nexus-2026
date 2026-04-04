        // PAGE ROUTING
        function switchPage(name) {
            document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
            document.querySelectorAll('.bn-tab').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.nav-tab').forEach(t => t.classList.remove('active'));
            const pg = document.getElementById('page-' + name);
            if (pg) { pg.classList.add('active'); pg.scrollTop = 0 }
            const bn = document.getElementById('bn-' + name);
            if (bn) bn.classList.add('active');
            const tabs = { 'home': 0, 'fertilizer': 1, 'schemes': 2, 'market': 3, 'chat': 4 };
            const navTabs = document.querySelectorAll('.nav-tab');
            if (tabs[name] !== undefined) navTabs[tabs[name]]?.classList.add('active');
            window.scrollTo(0, 0);

            // Re-initialize Lucide icons for the newly visible page
            if (window.lucide) {
                lucide.createIcons();
            }

            // Fetch schemes if loading for the first time
            if (name === 'schemes' && !window.schemesLoaded) {
                fetchSchemes();
                window.schemesLoaded = true;
            }

            // Fetch marketplace if loading for the first time
            if (name === 'market' && !window.marketLoaded) {
                fetchProducts();
                window.marketLoaded = true;
            }
        }

        // TOAST
        function showToast(msg) {
            const t = document.getElementById('toast');
            t.textContent = msg; t.classList.add('show');
            setTimeout(() => t.classList.remove('show'), 2500);
        }

        // REELS EDUCATION ENGINE
        async function fetchReels(category = 'all', langOverride = null) {
            const container = document.getElementById('reelsRow');
            if(!container) return;
            
            // Skeleton Loader
            container.innerHTML = `
                <div class="reel-card skeleton"></div>
                <div class="reel-card skeleton"></div>
                <div class="reel-card skeleton"></div>
            `;
            
            // Prefer explicitly set lang, fallback to local heuristic or default
            const isHindi = /[\u0900-\u097F]/.test(window.chatHistory.map(m=>m.content).join(" ")||'');
            const targetLang = langOverride || (isHindi ? "hi" : "en");
            
            try {
                const res = await fetch(`/api/reels?category=${category}&language=${targetLang}`);
                const data = await res.json();
                
                if(data.data && data.data.length > 0) {
                    container.innerHTML = ''; // clear loading state
                    data.data.forEach(reel => {
                        const card = document.createElement('div');
                        card.className = 'reel-card';
                        card.style.background = `linear-gradient(135deg, #111, #222)`;
                        card.innerHTML = `
                            <!-- Using standard generic thumbnail wrapper for safe iframe block -->
                            <div style="position:absolute;inset:0;opacity:0.6;overflow:hidden;border-radius:24px;">
                                <div style="display:flex;align-items:center;justify-content:center;height:100%;font-size:40px"><i data-lucide="play-circle" style="width:48px;height:48px"></i></div>
                            </div>
                            <div class="reel-gradient"></div>
                            <div class="reel-content" style="padding-bottom:10px;">
                                <div class="reel-user" style="color:var(--emerald);font-size:14px;">${reel.category.toUpperCase()}</div>
                                <div class="reel-desc" style="font-size:16px;font-weight:700;color:white;margin-bottom:6px">${reel.title}</div>
                                <div style="font-size:11px;color:rgba(255,255,255,0.8);margin-bottom:8px">${reel.summary}</div>
                                <div style="font-size:12px;color:var(--orange);font-weight:600;padding:6px;background:rgba(255,165,0,0.1);border-radius:6px;">
                                    💡 Tip: ${reel.action_tip}
                                </div>
                            </div>
                            <div class="reel-actions">
                                <div>
                                    <div class="reel-btn save-btn" onclick="toggleSaveReel(this, '${reel.id}')" title="Save for later"><span class="reel-emoji"><i data-lucide="bookmark"></i></span></div>
                                </div>
                                <div>
                                    <div class="reel-btn" onclick="toggleLearned(this)" title="Mark as Learned"><span class="reel-emoji"><i data-lucide="check-circle"></i></span></div>
                                </div>
                            </div>
                        `;
                        container.appendChild(card);
                    });
                    if (window.lucide) lucide.createIcons();
                } else {
                    container.innerHTML = '<div style="padding:20px;color:var(--text-secondary)">No educational reels found for this topic.</div>';
                }
            } catch(e) {
                console.error("Failed to load reels", e);
            }
        }

        function toggleSaveReel(btn, id) {
            btn.classList.toggle('saved');
            const iconContainer = btn.querySelector('.reel-emoji');
            
            if (btn.classList.contains('saved')) {
                iconContainer.innerHTML = '<i data-lucide="bookmark-check"></i>';
                btn.style.background = 'rgba(34, 197, 94, 0.4)';
                showToast('Lesson Saved');
            } else {
                iconContainer.innerHTML = '<i data-lucide="bookmark"></i>';
                btn.style.background = 'rgba(255,255,255,0.15)';
                showToast('Removed from Saved');
            }
            if (window.lucide) lucide.createIcons();
        }

        function toggleLearned(btn) {
            btn.style.background = 'var(--primary)';
            btn.style.color = 'white';
            showToast('Module Completed');
        }

        window.goToReels = function(category, lang) {
            switchPage('home'); // or scroll to reels section
            setTimeout(() => {
                const reelsSect = document.getElementById('reelsRow');
                if (reelsSect) {
                    reelsSect.scrollIntoView({ behavior: 'smooth', block: 'center' });
                    fetchReels(category, lang);
                }
            }, 300);
        }

        // SHARE MODAL
        function openShare() { document.getElementById('shareModal').classList.add('open') }
        function closeShare(e) { if (e.target === document.getElementById('shareModal')) closeShareDirect() }
        async function fetchWeather(lat, lon, locationName) {
            try {
                const response = await fetch(`/api/weather?lat=${lat}&lon=${lon}`);
                if (!response.ok) throw new Error('Weather API failed');
                const data = await response.json();
                
                // Weather Data Parsing
                const w = data.weather;
                document.getElementById('weatherLoc').innerText = locationName;
                document.getElementById('weatherTemp').innerText = `${Math.round(w.temperature)}°`;
                document.getElementById('weatherCond').innerText = `${w.condition} · Feels like ${Math.round(w.temperature + 2)}°`;
                document.getElementById('weatherIcon').innerText = w.icon;
                document.getElementById('weatherWind').innerText = `${Math.round(w.wind_speed)}km/h`;
                
                // Agents now have access to raw coordinates (data.location.lat/lon) for autonomous backend tool calling
                window.environmentalContext = data;
                console.log("Unified agent context fetched:", data);
            } catch (err) {
                console.error("Failed to fetch weather data from backend", err);
                showToast("Weather service temporarily unavailable.");
            }
        }

        async function fetchWeatherFromIP() {
            try {
                console.log("Falling back to IP-based location...");
                const locationResponse = await fetch('https://ipapi.co/json/');
                if (!locationResponse.ok) throw new Error("Failed to get IP location");
                
                const locationData = await locationResponse.json();
                const lat = locationData.latitude;
                const lon = locationData.longitude;
                const city = locationData.city || "Current Location";
                
                await fetchWeather(lat, lon, `${city}`);
            } catch (error) {
                console.error("IP location fallback failed:", error);
                showToast("Location access denied. Displaying default weather.");
            }
        }

        function getRealTimeWeather() {
            if (navigator.geolocation) {
                navigator.geolocation.getCurrentPosition(async (position) => {
                    const lat = position.coords.latitude;
                    const lon = position.coords.longitude;
                    await fetchWeather(lat, lon, `Current Location`);
                }, (error) => {
                    console.warn(`GPS Location failed (Error Code: ${error.code}). Attempting IP fallback.`, error);
                    fetchWeatherFromIP();
                }, { enableHighAccuracy: true, timeout: 5000, maximumAge: 0 });
            } else {
                console.warn("Geolocation is not supported by this browser. Attempting IP fallback.");
                fetchWeatherFromIP();
            }
        }

        // Initialize dynamic weather
        window.addEventListener('DOMContentLoaded', getRealTimeWeather);

        function closeShareDirect() { document.getElementById('shareModal').classList.remove('open') }

        // CROP ANALYSIS — calls local FastAPI backend
        let _diagnosisInProgress = false;

        function setDiagnosisStage(stage) {
            const stageEl = document.getElementById('diagStageText');
            if (stageEl) stageEl.textContent = stage;
        }

        async function analyzeCrop(event) {
            const file = event.target.files[0];
            if (!file || _diagnosisInProgress) return;

            // Validate on client side
            if (!file.type.startsWith('image/')) {
                showToast('Please upload an image file (JPG, PNG, etc.)');
                return;
            }
            if (file.size > 10 * 1024 * 1024) {
                showToast('Image too large — maximum 10MB');
                return;
            }

            _diagnosisInProgress = true;

            const resBox = document.getElementById('diagResult');
            const uploadZone = document.querySelector('.upload-zone');
            const uploadActions = document.querySelector('.upload-actions');

            // ── Show loading state with progress stages ──
            resBox.classList.remove('show');
            resBox.classList.add('loading');

            // Disable inputs
            if (uploadZone) uploadZone.style.pointerEvents = 'none';
            if (uploadActions) uploadActions.style.pointerEvents = 'none';

            // Inject loading UI into the result box
            resBox.querySelector('.diag-disease').innerText = 'Analyzing...';
            resBox.querySelector('.diag-confidence').innerText = '';
            document.getElementById('treatmentSteps').innerHTML =
                '<div id="diagStageText" style="text-align:center;padding:24px 0;color:var(--text-tertiary);font-size:14px;font-weight:700;">' +
                'Uploading image to AI Lab...</div>' +
                '<div class="skeleton" style="height:12px;margin-bottom:8px"></div>' +
                '<div class="skeleton" style="height:12px;margin-bottom:8px"></div>' +
                '<div class="skeleton" style="height:120px;margin-bottom:8px"></div>';
            resBox.classList.add('show');
            resBox.scrollIntoView({ behavior: 'smooth', block: 'start' });

            // Cycle through stage messages
            const stageTimer = setTimeout(() => setDiagnosisStage('Detecting disease...'), 2000);
            const stageTimer2 = setTimeout(() => setDiagnosisStage('Generating treatment plan...'), 5000);
            const stageTimer3 = setTimeout(() => setDiagnosisStage('Almost done — finalizing advice...'), 12000);

            try {
                const formData = new FormData();
                formData.append('file', file);

                // Pass unified environmental context to the AI pipeline
                if (window.environmentalContext) {
                    formData.append('context', JSON.stringify(window.environmentalContext));
                }

                // Use AbortController for timeout
                const controller = new AbortController();
                const timeoutId = setTimeout(() => controller.abort(), 45000);

                const resp = await fetch('/api/diagnose', {
                    method: 'POST',
                    body: formData,
                    signal: controller.signal
                });

                clearTimeout(timeoutId);

                if (!resp.ok) {
                    let errData;
                    try { errData = await resp.json(); } catch { errData = {}; }
                    const stage = errData.stage || 'unknown';
                    const stageLabels = { hf: 'Disease Detection', nvidia: 'AI Treatment', network: 'Network', validation: 'Image Check' };
                    throw new Error(`${stageLabels[stage] || 'Server'} failed: ${errData.error || 'Unknown error (status ' + resp.status + ')'}`);
                }

                const data = await resp.json();

                // ── Update UI with results ──
                resBox.querySelector('.diag-disease').innerText = `${data.disease} (${data.crop})`;
                resBox.querySelector('.diag-confidence').innerText =
                    `${data.confidence}% confidence · Detected ${data.crop}` +
                    (data.advice_source === 'fallback' ? ' · Local advice' : ' · AI advice');

                document.getElementById('severityFill').style.width = data.severity_pct + '%';
                document.getElementById('severityStatus').innerText = data.severity;

                // Format advice — convert markdown bold and newlines
                let adviceHtml = (data.advice || 'No advice available.')
                    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                    .replace(/\n/g, '<br>');
                    
                // Add Marketplace & Reels CTA
                const cleanDisease = (data.disease || '').replace(/[^a-zA-Z]/g, " ").trim() || data.crop || 'fungicide';
                adviceHtml += `
                 <div style="margin-top:24px;text-align:center;padding:16px;background:var(--surface-sunken);border-radius:12px;display:flex;flex-direction:column;gap:12px">
                    <button class="btn btn-primary" onclick="goToMarketplace('${cleanDisease}')"><i data-lucide="shopping-cart"></i> Shop Recommended Treatments</button>
                    <button class="btn btn-secondary" onclick="goToReels('disease')"><i data-lucide="play-circle"></i> Watch Treatment Guide</button>
                 </div>`;

                document.getElementById('treatmentSteps').innerHTML = adviceHtml;

                // Sync context engine to Chatbot
                window.chatContext = `User ran crop diagnosis. Detected: ${data.crop} with disease ${data.disease}. Severity: ${data.severity}. AI advice suggested ${data.advice || 'standard treatment'}.`;

                resBox.classList.remove('loading');
                resBox.classList.add('show');
                resBox.scrollIntoView({ behavior: 'smooth', block: 'start' });
                showToast('Diagnosis & treatment plan ready');

            } catch (err) {
                console.error('Diagnosis error:', err);
                resBox.classList.remove('loading');

                let userMessage = err.message;
                if (err.name === 'AbortError') {
                    userMessage = 'Request timed out — the AI is taking too long. Please try again.';
                }

                // Show error in result box instead of hiding it
                resBox.querySelector('.diag-disease').innerText = '❌ Diagnosis Failed';
                resBox.querySelector('.diag-confidence').innerText = '';
                document.getElementById('treatmentSteps').innerHTML =
                    `<div style="text-align:center;padding:20px 0;color:var(--orange);">` +
                    `<div style="font-size:24px;margin-bottom:12px;">⚠️</div>` +
                    `<div style="font-size:13px;line-height:1.6;">${userMessage}</div>` +
                    `<div style="margin-top:16px;font-size:12px;color:var(--gray-400);">Try uploading a clearer photo or check your connection.</div>` +
                    `</div>`;
                resBox.classList.add('show');
                showToast('Diagnosis failed — see details above');

            } finally {
                // Clean up timers and re-enable inputs
                clearTimeout(stageTimer);
                clearTimeout(stageTimer2);
                clearTimeout(stageTimer3);
                if (uploadZone) uploadZone.style.pointerEvents = '';
                if (uploadActions) uploadActions.style.pointerEvents = '';
                _diagnosisInProgress = false;
                // Reset file input so same file can be re-selected
                event.target.value = '';
            }
        }


        // FERTILIZER LOOKUP
        // Now queries the explicit database but purely used as a small utility
        function lookupFertilizer(val) {
            const box = document.getElementById('fertSearchResult');
            if (val.length < 2) { box.classList.remove('show'); return }
            box.innerHTML = `<div class="fert-sr-name">${val}</div><div class="fert-sr-desc" style="color:var(--gray-400)">Search integrated into the AI calculator. Please use the calculator below for recommendations.</div>`;
            box.classList.add('show');
        }

        // FERTILIZER CALCULATOR (HYBRID API DRIVEN)
        async function calculateFertilizer() {
            const btn = document.querySelector('.calc-btn');
            const resultBox = document.getElementById('fertResult');
            const tbody = document.getElementById('fertTableBody');
            const aiContainer = document.getElementById('aiAdviceContainer');

            // Gather inputs
            const payload = {
                crop: document.getElementById('cropType').value,
                land_size: parseFloat(document.getElementById('landSize').value) || 1,
                land_unit: document.getElementById('landUnit').value,
                soil_type: document.getElementById('soilType').value,
                growth_stage: document.getElementById('growthStage').value,
                nitrogen_soil: parseFloat(document.getElementById('nitrogen').value) || null,
                phosphorus_soil: parseFloat(document.getElementById('phosphorus').value) || null,
                potassium_soil: parseFloat(document.getElementById('potassium').value) || null,
                ph_soil: parseFloat(document.getElementById('soilPH').value) || null
            };

            btn.innerText = "Running Agronomy Engine...";
            tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;color:var(--text-tertiary);">Calculating algorithmic requirements...</td></tr>';
            aiContainer.style.display = 'none';
            resultBox.classList.add('show');

            try {
                const response = await fetch('/api/fertilizer/calculate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });

                if (!response.ok) {
                    throw new Error("Calculation engine error " + response.status);
                }

                const data = await response.json();
                
                // 1. Render Table
                tbody.innerHTML = '';
                
                // Add baseline NPK row
                tbody.innerHTML += `
                    <tr style="background:rgba(255,255,255,0.02)">
                        <td style="color:var(--primary)">Target NPK Requirement</td>
                        <td><strong>N: ${data.npk_required.N}kg, P: ${data.npk_required.P}kg, K: ${data.npk_required.K}kg</strong></td>
                        <td style="color:var(--gray-400);font-size:12px">Based on ${data.hectares_calculated} Hectares</td>
                        <td>-</td>
                    </tr>
                `;

                // Add fertilizer recommendations
                data.recommendations.forEach(rec => {
                    let ratingHtml = `<span style="color:var(--secondary)">${rec.rating.toUpperCase()}</span>`;
                    if (rec.type === 'organic') {
                        ratingHtml = `<span style="color:var(--green)">🌿 ${rec.rating.toUpperCase()}</span>`;
                    }
                    
                    const cleanName = rec.name.split('(')[0].trim();
                    const buyBtn = `<button class="btn btn-outline" style="padding:4px 8px; font-size:11px; margin-top:6px; width:100%" onclick="goToMarketplace('${cleanName}')"><i data-lucide="shopping-cart" style="width:10px;height:10px"></i> Buy</button>`;
                    
                    tbody.innerHTML += `
                        <tr>
                            <td>
                                <div style="font-weight:600">${rec.name}</div>
                                ${buyBtn}
                            </td>
                            <td style="vertical-align:top;padding-top:14px"><strong>${rec.quantity}</strong></td>
                            <td style="color:var(--gray-400);font-size:12px;vertical-align:top;padding-top:14px">${rec.timing}</td>
                            <td style="vertical-align:top;padding-top:14px">${ratingHtml}</td>
                        </tr>
                    `;
                });

                // 2. Render AI Advice
                if (data.ai_advice) {
                    aiContainer.style.display = 'block';
                    const safeAdvice = (data.ai_advice || "").toString();
                    aiContainer.innerHTML = `<strong style="color:var(--primary);"><i data-lucide="bot"></i> AI Agronomist Insights</strong><br><br>${safeAdvice.replace(/\\n/g, '<br>')}`;
                    aiContainer.innerHTML += `
                        <div style="margin-top:16px;">
                            <button class="btn btn-secondary" style="width:100%" onclick="goToReels('fertilizer')"><i data-lucide="play-circle"></i> Watch Application Tutorials</button>
                        </div>`;
                }

                // Sync context engine to Chatbot
                window.chatContext = `User ran fertilizer calculator for a ${payload.crop} field spanning ${payload.land_size} ${payload.land_unit} on ${payload.soil_type} soil at the ${payload.growth_stage} stage. Baseline requirement derived N: ${data.npk_required.N}, P: ${data.npk_required.P}, K: ${data.npk_required.K}. Recommendations generated: ${data.recommendations.map(r => r.name + ' (' + r.quantity + ')').join(', ')}. AI Advice given: ${data.ai_advice}`;

                resultBox.scrollIntoView({ behavior: 'smooth', block: 'start' });
                showToast('Hybrid Fertilizer plan ready');

            } catch (err) {
                console.error(err);
                tbody.innerHTML = `<tr><td colspan="4" style="text-align:center;color:var(--red);">Calculation failed: ${err.message}</td></tr>`;
            } finally {
                btn.innerHTML = '<i data-lucide="flask-conical"></i> Calculate My Fertilizer Plan';
                if (window.lucide) lucide.createIcons();
            }
        }

        // AI CHAT
        // ==========================================
        // AI CHAT ENGINE
        // ==========================================
        window.chatHistory = [];
        window.chatContext = "";
        window.voiceOutputEnabled = false;

        function toggleSpeaker() {
            window.voiceOutputEnabled = !window.voiceOutputEnabled;
            const btn = document.getElementById('speakerToggleBtn');
            btn.innerHTML = window.voiceOutputEnabled ? '<i data-lucide="volume-2"></i>' : '<i data-lucide="volume-x"></i>';
            showToast(window.voiceOutputEnabled ? "Voice Output Enabled" : "Voice Output Disabled");
            if (window.lucide) lucide.createIcons();
            if (!window.voiceOutputEnabled) {
                window.speechSynthesis.cancel();
            }
        }

        function speakResponse(text, lang) {
            if (!window.speechSynthesis) return;
            window.speechSynthesis.cancel(); // kill existing

            // Clean markdown for TTS
            const safeMessage = (text || "").toString();
            const cleanText = safeMessage.replace(/\\*\\*/g, '').replace(/#/g, '').replace(/\\*/g, '');
            const utterance = new SpeechSynthesisUtterance(cleanText);
            
            // Set basic language
            utterance.lang = lang === "hi" ? "hi-IN" : "en-IN";
            
            // Attempt to find a native voice explicitly
            const voices = window.speechSynthesis.getVoices();
            if (voices.length > 0) {
                const targetVoice = voices.find(v => v.lang.startsWith(lang));
                if (targetVoice) utterance.voice = targetVoice;
            }
            
            window.speechSynthesis.speak(utterance);
        }

        function startVoiceRecording() {
            if (!('webkitSpeechRecognition' in window) && !('SpeechRecognition' in window)) {
                showToast("Your browser doesn't support Voice Input");
                return;
            }
            
            const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
            const recognition = new SpeechRecognition();
            recognition.lang = 'hi-IN'; // Defaulting to capture both hinged Hindi natively well
            recognition.interimResults = false;
            recognition.maxAlternatives = 1;

            const micBtn = document.getElementById('micBtn');
            const originalStyle = micBtn.style.color;
            const originalBackground = micBtn.style.background;
            
            micBtn.style.color = "white";
            micBtn.style.background = "var(--red)";
            showToast("Listening... Speak now");

            recognition.start();

            recognition.onresult = function(event) {
                const transcript = event.results[0][0].transcript;
                document.getElementById('chatInput').value = transcript;
                sendChat();
            };

            recognition.onspeechend = function() {
                recognition.stop();
            };

            recognition.onend = function() {
                micBtn.style.color = originalStyle;
                micBtn.style.background = originalBackground;
            };

            recognition.onerror = function(event) {
                showToast("Voice recognition failed: " + event.error);
                micBtn.style.color = originalStyle;
                micBtn.style.background = originalBackground;
            };
        }

        async function sendChat() {
            const input = document.getElementById('chatInput');
            const sendBtn = document.querySelector('.send-btn');
            const userMessage = ((input?.value || "") + "").trim();

            if (!userMessage || userMessage.trim() === "") return;
            if (window._chatInFlight) return;

            const messages = document.getElementById('chatMessages');
            
            // Render user msg
            messages.innerHTML += `<div class="msg user"><div class="msg-bubble">${userMessage}</div><div class="msg-time">Now</div></div>`;
            input.value = '';
            
            // Render typing indicator
            const typing = document.createElement('div');
            typing.className = 'msg ai';
            typing.id = 'chatTypingInd';
            typing.innerHTML = '<div class="typing-indicator"><div class="typing-dot"></div><div class="typing-dot"></div><div class="typing-dot"></div></div>';
            messages.appendChild(typing);
            messages.scrollTop = messages.scrollHeight;

            // Lock Input
            window._chatInFlight = true;
            if (input) input.disabled = true;
            if (sendBtn) sendBtn.disabled = true;

            // Check Language Heuristics
            const isHindi = /[\u0900-\u097F]/.test(userMessage) || /kya|hai|kaise|karo/i.test(userMessage); // Devanagari or hinglish patterns
            const langStr = isHindi ? "hi" : "en";

            try {
                const chatHistory = Array.isArray(window.chatHistory) ? window.chatHistory : [];
                const chatApiUrl = 'http://localhost:8001/api/chat';

                // Render "Thinking…" in typing bubble for stability
                typing.innerHTML = '<div class="msg-bubble">Thinking…</div><div class="msg-time">Now</div>';

                const response = await fetch(chatApiUrl, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        message: userMessage,
                        language: langStr,
                        history: chatHistory,
                        context: window.chatContext
                    })
                });

                const data = await response.json();
                const reply = data?.reply || "No response received";
                
                // Track memory
                window.chatHistory = chatHistory;
                window.chatHistory.push({ role: 'user', content: userMessage });
                window.chatHistory.push({ role: 'assistant', content: reply });
                if (window.chatHistory.length > 8) {
                    window.chatHistory = window.chatHistory.slice(-8);
                }

                typing.remove();
                
                // Format reply and inject
                const cleanReply = (reply || "").replace(/\n/g, '<br>').replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
                messages.innerHTML += `<div class="msg ai"><div class="msg-bubble">${cleanReply}</div><div class="msg-time">Now</div></div>`;
                
                // Automatically scroll smoothly to bottom buffer
                setTimeout(() => { messages.scrollTop = messages.scrollHeight }, 100);

                // Play Audio if enabled
                if (window.voiceOutputEnabled) {
                    speakResponse(reply, langStr);
                }

            } catch (err) {
                typing.remove();
                const errMsg = err.message || "संवाद सेवा अभी उपलब्ध नहीं है। कृपया बाद में प्रयास करें।";
                messages.innerHTML += `<div class="msg ai"><div class="msg-bubble" style="background:rgba(255,0,0,0.1);color:var(--red)">${errMsg}</div><div class="msg-time">System</div></div>`;
                setTimeout(() => { messages.scrollTop = messages.scrollHeight }, 100);
            } finally {
                window._chatInFlight = false;
                if (input) {
                    input.disabled = false;
                    input.focus();
                }
                if (sendBtn) sendBtn.disabled = false;
            }
        }
        function sendSuggestion(text) {
            document.getElementById('chatInput').value = text;
            sendChat();
        }

        // NAV CATEGORY FILTER
        document.querySelectorAll('.market-cat').forEach(btn => {
            btn.addEventListener('click', function () {
                document.querySelectorAll('.market-cat').forEach(b => b.classList.remove('active'));
                this.classList.add('active');
                showToast('Showing: ' + this.textContent.trim());
            });
        });
        document.querySelectorAll('.scheme-filter').forEach(btn => {
            btn.addEventListener('click', function () {
                document.querySelectorAll('.scheme-filter').forEach(b => b.classList.remove('active'));
                this.classList.add('active');
            });
        });

        // ===== ANIME.JS ENTRANCE ORCHESTRATION =====
        document.addEventListener('DOMContentLoaded', () => {
            // Add click bounce to all buttons
            document.addEventListener('click', (e) => {
                const btn = e.target.closest('.btn, .calc-btn, .upload-btn, .expert-btn, .add-cart, .chat-send-btn, .nav-tab, .bn-tab, .scheme-apply-btn');
                if (btn) {
                    anime({
                        targets: btn,
                        scale: [1, 0.95, 1],
                        duration: 200,
                        easing: 'easeInOutQuad'
                    });
                }
            });

            // Hero entrance timeline
            const heroTl = anime.timeline({
                easing: 'cubicBezier(0.22, 1, 0.36, 1)',
                duration: 800,
            });
            heroTl
                .add({ targets: '.home-greeting', translateY: [20, 0], opacity: [0, 1] })
                .add({ targets: '.home-name', translateY: [30, 0], opacity: [0, 1] }, '-=600')
                .add({ targets: '.weather-widget', translateY: [40, 0], opacity: [0, 1], scale: [0.96, 1] }, '-=500')
                .add({ targets: '.ws-item', translateY: [20, 0], opacity: [0, 1], delay: anime.stagger(60) }, '-=400')
                .add({ targets: '.forecast-day', translateX: [30, 0], opacity: [0, 1], delay: anime.stagger(50) }, '-=500')
                .add({ targets: '.action-tile', scale: [0.8, 1], opacity: [0, 1], delay: anime.stagger(80, { from: 'center' }) }, '-=400')
                .add({ targets: '.scheme-card', translateX: [40, 0], opacity: [0, 1], delay: anime.stagger(100) }, '-=400')
                .add({ targets: '.seed-news-card', translateX: [-20, 0], opacity: [0, 1], delay: anime.stagger(80) }, '-=300')
                .add({ targets: '.reel-card', translateY: [30, 0], opacity: [0, 1], scale: [0.9, 1], delay: anime.stagger(80) }, '-=400');

            // Nav scroll effect
            let lastScroll = 0;
            window.addEventListener('scroll', () => {
                const nav = document.querySelector('.nav');
                if (window.scrollY > 20) {
                    nav.classList.add('scrolled');
                } else {
                    nav.classList.remove('scrolled');
                }
                lastScroll = window.scrollY;
            }, { passive: true });

            // Magnetic hover on action tiles
            document.querySelectorAll('.action-tile').forEach(tile => {
                tile.addEventListener('mousemove', (e) => {
                    const rect = tile.getBoundingClientRect();
                    const x = (e.clientX - rect.left - rect.width / 2) * 0.08;
                    const y = (e.clientY - rect.top - rect.height / 2) * 0.08;
                    tile.style.transform = `translateY(-4px) translate(${x}px, ${y}px) scale(1.02)`;
                });
                tile.addEventListener('mouseleave', () => {
                    tile.style.transform = '';
                });
            });

            // Intersection Observer for scroll reveals
            const revealObserver = new IntersectionObserver((entries) => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        anime({
                            targets: entry.target,
                            translateY: [25, 0],
                            opacity: [0, 1],
                            easing: 'cubicBezier(0.22, 1, 0.36, 1)',
                            duration: 600,
                        });
                        revealObserver.unobserve(entry.target);
                    }
                });
            }, { threshold: 0.1 });

            document.querySelectorAll('.scheme-item, .product-card, .disease-chip, .fert-card').forEach(el => {
                el.style.opacity = '0';
                revealObserver.observe(el);
            });
        });

        // Enhanced page switch with anime.js
        const originalSwitchPage = switchPage;
        switchPage = function(name) {
            originalSwitchPage(name);
            const pg = document.getElementById('page-' + name);
            if (!pg) return;
            // Animate visible elements
            const animTargets = pg.querySelectorAll('.scheme-item, .product-card, .disease-chip, .fert-card');
            animTargets.forEach(el => el.style.opacity = '1');
            anime({
                targets: pg.querySelectorAll('h1, .section-label, .section-header'),
                translateY: [15, 0],
                opacity: [0, 1],
                easing: 'cubicBezier(0.22, 1, 0.36, 1)',
                duration: 500,
                delay: anime.stagger(60),
            });
        };

        // MAGNETIC HOVER (Design Spells / Emil Kowalski style)
        document.querySelectorAll('.bn-tab, .bn-reel-btn').forEach(el => {
            el.addEventListener('mousemove', (e) => {
                const pos = el.getBoundingClientRect();
                const mx = e.clientX - pos.left - pos.width / 2;
                const my = e.clientY - pos.top - pos.height / 2;
                
                anime({
                    targets: el.querySelector('.bn-icon, .bn-reel-icon'),
                    translateX: mx * 0.35,
                    translateY: my * 0.35,
                    rotate: mx * 0.05,
                    duration: 100,
                    easing: 'linear'
                });
                
                if (el.classList.contains('bn-tab')) {
                    anime({
                        targets: el.querySelector('.bn-label'),
                        translateX: mx * 0.1,
                        translateY: my * 0.1,
                        duration: 100,
                        easing: 'linear'
                    });
                }
            });
            
            el.addEventListener('mouseleave', () => {
                anime({
                    targets: el.querySelector('.bn-icon, .bn-reel-icon, .bn-label'),
                    translateX: 0,
                    translateY: 0,
                    rotate: 0,
                    duration: 600,
                    easing: 'spring(1, 80, 10, 0)'
                });
            });

            el.addEventListener('mousedown', () => {
                anime({
                    targets: el,
                    scale: 0.92,
                    duration: 120,
                    easing: 'easeOutQuart'
                });
            });

            el.addEventListener('mouseup', () => {
                anime({
                    targets: el,
                    scale: 1,
                    duration: 400,
                    easing: 'spring(1, 80, 10, 0)'
                });
            });
        });

// ==========================================
// GOVERNMENT SCHEMES LOGIC
// ==========================================

let allSchemes = []; // cached global variable

async function fetchSchemes() {
    const listDiv = document.getElementById('schemeList');
    listDiv.innerHTML = `
        <div class="scheme-item skeleton" style="height:200px"></div>
        <div class="scheme-item skeleton" style="height:200px"></div>
        <div class="scheme-item skeleton" style="height:200px"></div>
    `;
    try {
        const res = await fetch('/api/schemes');
        const json = await res.json();
        if (json.status === "success") {
            allSchemes = json.data;
            renderSchemes(allSchemes);
        } else {
            throw new Error("Failed to load");
        }
    } catch (e) {
        listDiv.innerHTML = `<div style="text-align:center;padding:40px;color:var(--red);">Error loading schemes: ${e.message}. Please try again later.</div>`;
    }
}

function renderSchemes(schemesData) {
    const listDiv = document.getElementById('schemeList');
    if (!schemesData || schemesData.length === 0) {
        listDiv.innerHTML = '<div style="text-align:center;padding:40px;color:var(--gray-400);">No schemes matched your criteria.</div>';
        return;
    }

    listDiv.innerHTML = '';
    schemesData.forEach(scheme => {
        let tagsHtml = '';
        if (scheme.match_reason) {
            tagsHtml += `<span class="scheme-tag" style="background:var(--secondary);color:white;border:none;">✨ Top Match</span>`;
        } else {
            tagsHtml += `<span class="scheme-tag">You Qualify ✓</span>`;
        }

        (scheme.tags || []).forEach(t => {
            tagsHtml += `<span class="scheme-tag">${t}</span>`;
        });

        let reasonHtml = scheme.match_reason 
            ? `<div style="font-size:12px;color:var(--secondary);font-weight:600;margin-top:8px;">💡 ${scheme.match_reason}</div>` 
            : '';

        listDiv.innerHTML += `
            <div class="scheme-item">
                <div class="scheme-item-header">
                    <div class="scheme-item-title">${scheme.name}</div>
                    <div class="scheme-item-amt">${scheme.subsidy}</div>
                </div>
                <div class="scheme-item-desc">${scheme.description}</div>
                ${reasonHtml}
                <div class="scheme-tags">${tagsHtml}</div>
                <div class="scheme-doc-btn" onclick="window.open('${scheme.doc_link}', '_blank')">
                    <div class="scheme-doc-icon"><i data-lucide="file-text"></i></div>
                    <div class="scheme-doc-text">Download official guidelines (PDF)</div>
                </div>
                <div class="scheme-footer">
                    <div class="scheme-deadline2"><i data-lucide="clock" style="width:14px;height:14px;display:inline-block;vertical-align:middle"></i> ${scheme.deadline}</div>
                    <button class="btn btn-primary btn-sm scheme-apply-btn" style="padding:8px 16px; font-size:12px" onclick="window.open('${scheme.apply_link}', '_blank')">Apply Now</button>
                </div>
            </div>
        `;
    });
    if (window.lucide) lucide.createIcons();
}

function filterSchemes(tag) {
    // Update active UI tab
    document.querySelectorAll('.scheme-filter').forEach(b => b.classList.remove('active'));
    event.target.classList.add('active');

    if (tag === 'All') {
        renderSchemes(allSchemes);
        return;
    }
    const filtered = allSchemes.filter(s => s.tags && s.tags.includes(tag));
    renderSchemes(filtered);
}

// Modal Logic
function openSchemeModal() {
    document.getElementById('schemeModal').style.display = 'flex';
}

function closeSchemeModal() {
    document.getElementById('schemeModal').style.display = 'none';
}

async function submitPersonalizedSchemes() {
    const headerStatus = document.getElementById('schemePersonalizationStatus');
    const btn = event.target;
    
    const state = document.getElementById('schemeState').value;
    const crop = document.getElementById('schemeCrop').value;
    const land = document.getElementById('schemeLand').value;
    const type = document.getElementById('schemeType').value;

    btn.innerText = "Finding Schemes...";
    btn.disabled = true;

    try {
        const res = await fetch('/api/schemes/personalized', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ state, crop, land_size: parseFloat(land)||0, farmer_type: type })
        });
        const json = await res.json();
        
        allSchemes = json.data;
        renderSchemes(allSchemes);
        
        showToast(json.message || "Schemes updated");
        headerStatus.innerText = `Personalised for · ${state} · ${crop} · ${type} Farmer`;
        
        closeSchemeModal();
        
        // Reset filter chips to All
        document.querySelectorAll('.scheme-filter').forEach(b => b.classList.remove('active'));
        document.querySelector('.scheme-filter').classList.add('active');
        
    } catch (e) {
        showToast("Error filtering schemes");
        console.error(e);
    } finally {
        btn.innerText = "Show Matching Schemes";
        btn.disabled = false;
    }
}

// ==========================================
// FARMER MARKETPLACE LOGIC
// ==========================================

async function fetchProducts(category = null, tag = null) {
    const grid = document.getElementById('marketGridContainer');
    grid.innerHTML = `
        <div class="product-card skeleton" style="height:280px"></div>
        <div class="product-card skeleton" style="height:280px"></div>
        <div class="product-card skeleton" style="height:280px"></div>
        <div class="product-card skeleton" style="height:280px"></div>
    `;
    
    let url = '/api/products';
    const params = new URLSearchParams();
    if (category && category !== 'all') params.append('category', category);
    if (tag) params.append('tag', tag);
    if (params.toString()) url += '?' + params.toString();

    try {
        const res = await fetch(url);
        const json = await res.json();
        
        if (!json.data || json.data.length === 0) {
            grid.innerHTML = '<div style="grid-column:1/-1;text-align:center;padding:40px;color:var(--gray-400);">No products found matching your criteria.</div>';
            return;
        }

        grid.innerHTML = '';
        json.data.forEach(p => {
            let badgeHtml = p.rating ? `<span class="product-badge" ${p.type === 'organic' ? 'style="background:var(--green);color:white;"' : ''}>${p.rating}</span>` : '';
            const fallbackImage = "https://images.unsplash.com/photo-1501004318641-b39e6451bec6";
            const imageUrl = p.image || fallbackImage;

            grid.innerHTML += `
                <div class="product-card">
                    <div class="product-img">
                        <img src="${imageUrl}" alt="${p.name}" loading="lazy" onerror="this.onerror=null;this.src='${fallbackImage}';">
                        ${badgeHtml}
                    </div>
                    <div class="product-info">
                        <div class="product-name" style="font-size:14px;font-weight:600">${p.name}</div>
                        <div class="product-seller" style="font-size:12px;color:var(--gray-400);margin-bottom:8px">${p.description.substring(0, 45)}...</div>
                        <div class="product-footer" style="display:flex;justify-content:space-between;align-items:center;">
                            <div><span class="product-price" style="font-weight:bold;color:var(--text-primary)">${p.price.split('/')[0]}</span><span class="product-unit" style="font-size:11px;color:var(--text-tertiary)">/${p.price.split('/')[1] || 'unit'}</span></div>
                            <button class="btn btn-primary btn-sm add-cart" style="padding:6px 12px; font-size:12px" onclick="window.open('${p.buy_link}', '_blank')">Buy</button>
                        </div>
                    </div>
                </div>
            `;
        });
        if (window.lucide) lucide.createIcons();
    } catch (e) {
        grid.innerHTML = `<div style="grid-column:1/-1;text-align:center;color:var(--red);">Failed to load products.</div>`;
    }
}

function filterProducts(category, btnElement) {
    document.querySelectorAll('.market-cat').forEach(b => b.classList.remove('active'));
    if (btnElement) btnElement.classList.add('active');
    document.getElementById('marketSearchInput').value = '';
    fetchProducts(category, null);
}

let searchTimeout;
function searchProducts(query) {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => {
        document.querySelectorAll('.market-cat').forEach(b => b.classList.remove('active'));
        document.querySelector('.market-cat').classList.add('active'); // reset to All visually
        fetchProducts(null, query);
    }, 400);
}

function goToMarketplace(query) {
    switchPage('market');
    document.getElementById('marketSearchInput').value = query;
    searchProducts(query);
}