# AgriNexus 2026 🌱

AgriNexus is an intelligent, AI-powered farming platform designed to empower farmers with actionable insights, precision agriculture tools, access to government schemes, and reliable crop diagnosis.

## 🌟 Key Features

- **Crop Diagnosis (Vision AI):** Upload a photo of a crop to get instant disease analysis. Powered by a Hugging Face MobileNetV2 identification model coupled with NVIDIA Nemotron 49B for actionable, autonomous treatment plans.
- **Fertilizer Calculator (Precision Farming):** Computes exact NPK (Nitrogen, Phosphorus, Potassium) requirements based on crop type, land size, soil type, and growth stage. Recommends organic and chemical options. 
- **Government Schemes Portal:** Find and filter personalized agricultural benefits, subsidies, and insurance programs based on state, land capacity, and farmer type (e.g., PM Kisan, PMFBY).
- **Farmer Marketplace:** A curated hub to browse quality seeds, fertilizers, pesticides, and farm tools.
- **Micro-Climate Weather Widget:** Agentic integration with real-time weather and soil health data.
- **AI Conversational Assistant:** Ask anything about farming, from weather impact to seed recommendations.

## 🛠️ Tech Stack

- **Frontend:** Vanilla HTML5, CSS3, JavaScript (ES6+), Anime.js for animations, and Lucide Icons. Responsive layout mapped to a modern, dynamic UI.
- **Backend:** Python 3.x, FastAPI, Uvicorn, HTTPX.
- **AI & Data Models:** 
  - Hugging Face API (`linkanjarad/mobilenet_v2_1.0_224-plant-disease-identification`)
  - NVIDIA NIM APIs (`nvidia/llama-3.3-nemotron-super-49b-v1.5`) via AsyncOpenAI
  - Open-Meteo for real-time weather tracking

## 🚀 Getting Started

### Prerequisites

- Python 3.9+
- An active [Hugging Face](https://huggingface.co/) Token (for vision AI)
- An active [NVIDIA NGC](https://build.nvidia.com/) API Key (for LLM reasoning)

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/your-username/agri-nexus-2026.git
   cd agri-nexus-2026
   ```

2. **Set up the backend environment:**
   Install backend dependencies:
   ```bash
   pip install fastapi uvicorn httpx openai python-dotenv pydantic python-multipart
   ```

3. **Configure Environment Variables:**
   Create a `.env` file in the root directory and add your API keys:
   ```env
   HF_TOKEN=your_hugging_face_token_here
   NVIDIA_KEY=your_nvidia_api_key_here
   ```

4. **Run the Server:**
   Start the FastAPI development server:
   ```bash
   python3 server.py
   ```
   *The server runs locally on port 8001.*

5. **Access the App:**
   Open your browser and navigate to:
   `http://localhost:8001/agrinexus.html`

## 📂 Project Structure

- `server.py`: The FastAPI backend handling computer vision routing, NVIDIA tool-use logic, govt schemes filtering, and algorithmic fertilizer calculation.
- `agrinexus.html`: The monolithic Single Page Application structure for the platform.
- `styles.css`: Robust custom CSS emphasizing modern UI with glassmorphism and smooth aesthetics.
- `index.js`: State management, DOM manipulation, camera interactions, and fetch calls to the server APIs.
- `.env`: API credentials (do not commit to version control).



