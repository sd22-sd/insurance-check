import React, { useState, useRef } from "react";
import "./App.css";

const BASE = "https://insurance-check.onrender.com";
const WS_BASE = BASE.replace("http", "ws");

export default function App() {
  const [step, setStep] = useState("claim");
  const [claimType, setClaimType] = useState(null);
  const [language, setLanguage] = useState(null);
  const [question, setQuestion] = useState("");
  const [completed, setCompleted] = useState(false);
  const [aiSpeaking, setAiSpeaking] = useState(false);
  const [transcript, setTranscript] = useState([]);
  const [location, setLocation] = useState(null);

  const audioWsRef = useRef(null);
  const videoRef = useRef(null);
  const recorderRef = useRef(null);
  const sessionIdRef = useRef(null);
  const videoChunksRef = useRef([]);
  const streamRef = useRef(null);
  const segmentTimerRef = useRef(null);

  const audioContextRef = useRef(null);
  const processorRef = useRef(null);

  /* ================= LOCATION ================= */
const getLocation = () =>
  new Promise((resolve) => {
    if (!navigator.geolocation) return resolve(null);

    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const loc = {
          latitude: pos.coords.latitude,
          longitude: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
        };
        console.log("Browser GPS:", loc);
        setLocation(loc);
        resolve(loc);
      },
      (err) => {
        console.log("Location error:", err);
        resolve(null);
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 0,
      }
    );
  });

  /* ================= VIDEO (FIXED SEGMENT RECORDING) ================= */
  const startVideoStream = async () => {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: true,
    });

    streamRef.current = stream;
    videoRef.current.srcObject = stream;
    await videoRef.current.play();

    const recordSegment = () => {
      const recorder = new MediaRecorder(stream, {
        mimeType: "video/webm",
      });

      let chunk = null;

      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) {
          chunk = e.data;
        }
      };

      recorder.onstop = () => {
        if (chunk) {
          console.log("Segment recorded:", chunk.size);
          videoChunksRef.current.push(chunk);
        }

        // If interview still running → start next segment
        if (!completed) {
          recordSegment();
        }
      };

      recorder.start();
      recorderRef.current = recorder;

      segmentTimerRef.current = setTimeout(() => {
        if (recorder.state === "recording") {
          recorder.stop();
        }
      }, 30000); // 30 seconds
    };

    recordSegment();

    console.log("Video recording started with 30s restart mode");
  };

  const uploadAllClips = async () => {
    if (!sessionIdRef.current) {
      console.log("Session ID missing — upload aborted");
      return;
    }

    console.log("Uploading clips with session:", sessionIdRef.current);

    for (let i = 0; i < videoChunksRef.current.length; i++) {
      const formData = new FormData();
      formData.append("session_id", sessionIdRef.current);
      formData.append("file", videoChunksRef.current[i]);

      try {
        const res = await fetch(`${BASE}/upload-video`, {
          method: "POST",
          body: formData,
        });

        const result = await res.json();
        console.log(`Clip ${i + 1} upload result:`, result);
      } catch (err) {
        console.log("Upload error:", err);
      }
    }

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
    }
  };

  /* ================= AUDIO ================= */
  const startAudioStream = async () => {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: true,
    });

    const audioContext = new AudioContext({ sampleRate: 48000 });
    audioContextRef.current = audioContext;

    const input = audioContext.createMediaStreamSource(stream);
    const analyser = audioContext.createAnalyser();
    analyser.fftSize = 2048;

    const processor = audioContext.createScriptProcessor(4096, 1, 1);
    processorRef.current = processor;

    input.connect(analyser);
    analyser.connect(processor);
    processor.connect(audioContext.destination);

    const dataArray = new Uint8Array(analyser.frequencyBinCount);

    let silenceStart = null;
    let pcmBuffer = [];
    let hasSent = false;

    processor.onaudioprocess = (e) => {
      if (aiSpeaking) return;

      const floatData = e.inputBuffer.getChannelData(0);
      const pcm16 = new Int16Array(floatData.length);

      for (let i = 0; i < floatData.length; i++) {
        pcm16[i] = floatData[i] * 32767;
      }

      pcmBuffer.push(...pcm16);

      analyser.getByteFrequencyData(dataArray);
      const volume =
        dataArray.reduce((a, b) => a + b) / dataArray.length;

      if (volume < 8) {
        if (!silenceStart) silenceStart = Date.now();

        if (Date.now() - silenceStart > 5000 && !hasSent) {
          if (
            audioWsRef.current?.readyState === WebSocket.OPEN &&
            pcmBuffer.length > 0
          ) {
            const finalBuffer = new Int16Array(pcmBuffer);
            audioWsRef.current.send(finalBuffer.buffer);
            hasSent = true;
          }
          pcmBuffer = [];
        }
      } else {
        silenceStart = null;
        hasSent = false;
      }
    };
  };

  const stopAudioStream = () => {
    processorRef.current?.disconnect();
    audioContextRef.current?.close();
  };

  /* ================= START INTERVIEW ================= */
  const startInterview = async () => {
    setStep("interview");
    setCompleted(false);
    setTranscript([]);
    videoChunksRef.current = [];

    const loc = await getLocation();

    audioWsRef.current = new WebSocket(`${WS_BASE}/ws/audio`);

    audioWsRef.current.onopen = () => {
      audioWsRef.current.send(
        JSON.stringify({
          claim_type: claimType,
          language,
          location: loc,
        })
      );
    };

    audioWsRef.current.onmessage = async (e) => {
      const data = JSON.parse(e.data);

      if (data.type === "location_update") {
        setLocation((prev) => ({
          ...prev,
          full_address: data.full_address,
        }));
      }

      if (data.type === "session") {
        sessionIdRef.current = data.session_id;
        await startVideoStream();
        await startAudioStream();
      }

      if (data.type === "question") {
        setQuestion(data.text);
        setAiSpeaking(true);

        const audio = new Audio(
          `data:audio/mp3;base64,${data.audio}`
        );
        audio.onended = () => setAiSpeaking(false);
        audio.play();
      }

      if (data.type === "completed") {
        setCompleted(true);
        stopAudioStream();
        setTranscript(data.qa);

        if (recorderRef.current) {
          recorderRef.current.stop();
        }

        clearTimeout(segmentTimerRef.current);

        await uploadAllClips();
      }
    };
  };

  /* ================= UI ================= */
  return (
    <div className="page">
      <div className="container">
        <h1>Insurance Verification</h1>
        {/* <h1>ClaimSure AI</h1> */}

        {step === "claim" && (
          <div className="step">
            <button onClick={() => { setClaimType("health"); setStep("language"); }}>
              Health Insurance
            </button>
            {/* <button onClick={() => { setClaimType("motor"); setStep("language"); }}>
              Motor Insurance
            </button> */}
          </div>
        )}

        {step === "language" && (
          <div className="step">
            <button
              onClick={() => {
                setLanguage("en");
                setStep("start");
              }}
            >
              English
            </button>

            <button
              onClick={() => {
                setLanguage("hi");
                setStep("start");
              }}
            >
              Hindi
            </button>
          </div>
        )}

        {step === "start" && (
          <div className="step">
            <h2>Ready to Begin?</h2>
            <p>Language Selected: {language === "en" ? "English" : "Hindi"}</p>

            <button onClick={startInterview}>
              Start Interview
            </button>
          </div>
        )}

        {step === "interview" && (
          <div className="interview-layout">
            <div className="left">
              <video ref={videoRef} autoPlay muted playsInline />
            </div>
            <div className="right">
              <h3>{question}</h3>
              {location && (
                <p>
                  📍 {location.full_address
                    ? location.full_address
                    : `Lat: ${location.latitude}, Lon: ${location.longitude}`}
                </p>
              )}
              <p>{completed ? "Interview completed." : "Recording..."}</p>
            </div>
          </div>
        )}

        {completed && (
          <div className="summary">
            <h2>Interview Summary</h2>
            {transcript.map((item, i) => (
              <div key={i}>
                <strong>Q:</strong> {item.question}
                <br />
                <strong>A:</strong> {item.answer}
                <hr />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
