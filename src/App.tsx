/**
 * HyperOS - AI Desktop Agent Frontend
 * A beautiful, transparent overlay UI for the vision-enabled AI agent
 */

import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
    Zap,
    StopCircle,
    Mic,
    Send,
    Loader2,
    AlertCircle,
    Minimize2,
    X,
} from 'lucide-react';

// API configuration
const API_BASE = 'http://127.0.0.1:8000';

// Types
interface ApiStep {
    step: number;
    thinking: string;
    action: string;
    parameters?: Record<string, any>;
    done?: boolean;
}

interface TaskResponse {
    status: 'success' | 'error' | 'timeout' | 'cancelled';
    message?: string;
    history?: ApiStep[];
    steps_completed?: number;
}

type TranscriptRole = 'user' | 'agent' | 'system';

interface TranscriptLine {
    id: string;
    role: TranscriptRole;
    text: string;
    timestamp: number;
}

const formatParamsInline = (params?: Record<string, any>) => {
    if (!params || typeof params !== 'object') return '';
    const entries = Object.entries(params)
        .filter(([, v]) => v !== undefined && v !== null && String(v).length > 0)
        .slice(0, 4)
        .map(([k, v]) => `${k}=${JSON.stringify(v)}`);
    return entries.length ? ` ${entries.join(' ')}` : '';
};

const stepsToTerminalLines = (history?: ApiStep[]) => {
    if (!history || !history.length) return [];
    return history.map((s) => {
        const action = (s.action || 'unknown').toString();
        const thinking = (s.thinking || '').toString();
        const paramsInline = formatParamsInline(s.parameters);
        const base = `[${s.step}] ${action}${paramsInline}`;
        return thinking ? `${base}\n  ↳ ${thinking}` : base;
    });
};

const shouldAutoHideOverlay = (history?: ApiStep[], message?: string) => {
    if (!history || history.length === 0) return false;
    const last = history[history.length - 1];
    const action = (last.action || '').toString();
    const openishActions = new Set([
        'web_search',
        'youtube_search',
        'open_website',
        'open_any_website',
        'gmail_compose',
        'maps_search',
        'wiki_search',
        'image_search',
        'open_app',
        'open_folder',
        'open_file_explorer',
        'open_task_manager',
        'open_settings',
    ]);
    if (openishActions.has(action)) return true;
    const msg = (message || '').toLowerCase();
    return /opening |searching |results for /.test(msg);
};

function App() {
    // State
    const [isVisible, setIsVisible] = useState(true);
    const [taskInput, setTaskInput] = useState('');
    const [isProcessing, setIsProcessing] = useState(false);
    const [transcript, setTranscript] = useState<TranscriptLine[]>([
        {
            id: 'boot',
            role: 'system',
            text: 'HyperOS terminal ready. Type "help" for commands.',
            timestamp: Date.now()
        }
    ]);
    const [error, setError] = useState<string | null>(null);
    const [currentStatus, setCurrentStatus] = useState<string>('');

    // Refs
    const scrollRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<HTMLTextAreaElement>(null);
    const containerRef = useRef<HTMLDivElement>(null);
    const lastInsideRef = useRef<boolean>(false);

    // Auto-scroll on new transcript lines
    useEffect(() => {
        if (scrollRef.current) {
            scrollRef.current.scrollTo({
                top: scrollRef.current.scrollHeight,
                behavior: 'smooth'
            });
        }
    }, [transcript, isProcessing]);

    // Handle click-through for transparent areas
    useEffect(() => {
        const handleMouseMove = (e: MouseEvent) => {
            if (containerRef.current && window.hyperOS) {
                const rect = containerRef.current.getBoundingClientRect();
                const isInside = (
                    e.clientX >= rect.left &&
                    e.clientX <= rect.right &&
                    e.clientY >= rect.top &&
                    e.clientY <= rect.bottom
                );

                if (isInside !== lastInsideRef.current) {
                    window.hyperOS.setClickThrough(!isInside);
                    lastInsideRef.current = isInside;
                }
            }
        };

        window.addEventListener('mousemove', handleMouseMove);
        return () => window.removeEventListener('mousemove', handleMouseMove);
    }, []);

    // Auto-dismiss error
    useEffect(() => {
        if (error) {
            const timer = setTimeout(() => setError(null), 5000);
            return () => clearTimeout(timer);
        }
    }, [error]);

    const pushLine = useCallback((role: TranscriptRole, text: string) => {
        setTranscript((prev) => [
            ...prev,
            {
                id: `${Date.now()}_${Math.random().toString(16).slice(2)}`,
                role,
                text,
                timestamp: Date.now()
            }
        ]);
    }, []);

    // Submit task
    const handleSubmit = async () => {
        if (!taskInput.trim() || isProcessing) return;

        const input = taskInput.trim();
        setTaskInput('');
        setIsProcessing(true);
        setError(null);
        setCurrentStatus('Executing...');
        pushLine('user', input);

        // Local help (no backend call)
        if (input.toLowerCase() === 'help' || input === '?') {
            pushLine(
                'agent',
                [
                    'Commands you can run right now (no API keys):',
                    '- open chrome | open notepad | open settings wifi | open downloads',
                    '- close chrome | close notepad',
                    '- search google for <anything>',
                    '- search youtube for <anything>',
                    '- open <website.com> | open github | open gmail (compose email)',
                    '- create folder <name> on desktop|downloads|documents',
                    '- create file <name> with text <text> on desktop',
                    '- list files in downloads|desktop|documents',
                    '- move pdf files from downloads to documents',
                    '- organize downloads',
                    '- screenshot | show desktop | maximize window | minimize window | close window',
                    '- set volume to 30 | mute volume | play pause | next track | previous track',
                ].join('\n')
            );
            setIsProcessing(false);
            setCurrentStatus('');
            return;
        }

        try {
            const response = await fetch(`${API_BASE}/api/command`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ command: input })
            });

            if (!response.ok) {
                throw new Error(`Server error: ${response.status}`);
            }

            const data: TaskResponse = await response.json();

            if (data.status === 'success' || data.status === 'timeout') {
                const lines = stepsToTerminalLines(data.history);
                if (lines.length) {
                    pushLine('agent', lines.join('\n'));
                }
                if (data.message) {
                    pushLine('agent', data.message);
                }
                setCurrentStatus(data.message || 'Done');

                // For "open/search" style commands, automatically hide the overlay
                // so the user immediately sees the app/tab that was opened.
                if (shouldAutoHideOverlay(data.history, data.message)) {
                    setTimeout(() => {
                        window.hyperOS?.hideWindow();
                    }, 300);
                }
            } else if (data.status === 'cancelled') {
                pushLine('system', 'Cancelled.');
                setCurrentStatus('Task cancelled');
            } else {
                throw new Error(data.message || 'Task failed');
            }
        } catch (err) {
            const errorMessage = err instanceof Error ? err.message : 'Connection failed';
            setError(errorMessage);
            setCurrentStatus('');
        } finally {
            setIsProcessing(false);
        }
    };

    // Cancel task
    const handleCancel = async () => {
        try {
            await fetch(`${API_BASE}/cancel`, { method: 'POST' });
            pushLine('system', 'Cancel requested...');
            setCurrentStatus('Cancelling...');
        } catch {
            setError('Failed to cancel task');
        }
    };

    // Handle keyboard shortcuts
    const handleKeyDown = (e: React.KeyboardEvent) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSubmit();
        }
    };

    return (
        <div className="h-screen w-full relative overflow-hidden pointer-events-none select-none font-mono text-white">

            {/* Error Toast */}
            {error && (
                <div className="absolute top-6 right-6 z-50 pointer-events-auto animate-slide-down">
                    <div className="flex items-center gap-3 px-4 py-3 bg-red-500/90 backdrop-blur-xl rounded-xl border border-red-400/30 shadow-2xl">
                        <AlertCircle className="w-5 h-5 text-white" />
                        <span className="text-sm font-medium">{error}</span>
                        <button
                            onClick={() => setError(null)}
                            className="ml-2 hover:bg-white/10 p-1 rounded-lg transition-colors"
                        >
                            <X className="w-4 h-4" />
                        </button>
                    </div>
                </div>
            )}

            {/* Processing Indicator */}
            {isProcessing && (
                <div className="absolute top-6 left-1/2 -translate-x-1/2 z-50 animate-fade-in">
                    <div className="flex items-center gap-3 px-5 py-3 bg-black/80 backdrop-blur-xl rounded-full border border-emerald-500/20 shadow-2xl">
                        <div className="relative">
                            <div className="w-3 h-3 rounded-full bg-emerald-400 animate-pulse" />
                            <div className="absolute inset-0 w-3 h-3 rounded-full bg-emerald-400 animate-ping" />
                        </div>
                        <span className="text-xs font-semibold text-emerald-200/80 uppercase tracking-wider">
                            running
                        </span>
                    </div>
                </div>
            )}

            {/* Main UI Container */}
            <div
                ref={containerRef}
                className="absolute right-6 top-1/2 -translate-y-1/2 w-[520px] h-[720px] 
                           bg-black/85 backdrop-blur-2xl border border-emerald-500/20 rounded-2xl 
                           shadow-[0_0_80px_rgba(0,0,0,0.85),0_0_40px_rgba(16,185,129,0.08)]
                           flex flex-col overflow-hidden pointer-events-auto
                           animate-slide-in ring-1 ring-emerald-500/10"
            >
                {/* Header */}
                <div className="px-5 py-4 flex items-center justify-between border-b border-emerald-500/15">
                    <div className="flex items-center gap-3">
                        <div className="w-9 h-9 rounded-xl bg-emerald-500/15 border border-emerald-500/25 flex items-center justify-center">
                            <Zap className="w-5 h-5 text-emerald-300" />
                        </div>
                        <div className="leading-tight">
                            <div className="text-sm font-semibold text-emerald-200">HyperOS</div>
                            <div className="text-[10px] text-emerald-200/50">desktop assistant terminal</div>
                        </div>
                    </div>
                    <div className="flex items-center gap-2">
                        <button
                            onClick={() => window.hyperOS?.hideWindow()}
                            className="p-2.5 rounded-xl hover:bg-emerald-500/10 transition-colors group"
                        >
                            <Minimize2 className="w-5 h-5 text-emerald-200/50 group-hover:text-emerald-200/70 transition-colors" />
                        </button>
                    </div>
                </div>

                {/* Terminal transcript */}
                <div ref={scrollRef} className="flex-1 overflow-y-auto px-5 py-4 space-y-3">
                    {transcript.map((line) => {
                        const prefix =
                            line.role === 'user' ? 'you' : line.role === 'agent' ? 'hyperos' : 'system';
                        const color =
                            line.role === 'user'
                                ? 'text-cyan-200'
                                : line.role === 'agent'
                                    ? 'text-emerald-200'
                                    : 'text-amber-200';

                        return (
                            <div key={line.id} className="text-xs leading-relaxed whitespace-pre-wrap">
                                <span className={`${color} font-semibold`}>{prefix}</span>
                                <span className="text-emerald-200/40">{'>'} </span>
                                <span className="text-white/80">{line.text}</span>
                            </div>
                        );
                    })}

                    {isProcessing && (
                        <div className="text-xs leading-relaxed whitespace-pre-wrap">
                            <span className="text-emerald-200 font-semibold">hyperos</span>
                            <span className="text-emerald-200/40">{'>'} </span>
                            <span className="inline-flex items-center gap-2 text-white/70">
                                <Loader2 className="w-3.5 h-3.5 text-emerald-300 animate-spin" />
                                {currentStatus || 'working...'}
                            </span>
                        </div>
                    )}
                </div>

                {/* Input Area */}
                <div className="px-5 py-4 border-t border-emerald-500/15">
                    <div className="flex items-end gap-2">
                        <div className="text-xs text-emerald-200/70 pb-2 select-none">you&gt;</div>
                        <textarea
                            ref={inputRef}
                            value={taskInput}
                            onChange={(e) => setTaskInput(e.target.value)}
                            onKeyDown={handleKeyDown}
                            placeholder='Try: search youtube for "digital art"'
                            rows={2}
                            disabled={isProcessing}
                            className="flex-1 bg-black/50 border border-emerald-500/20 rounded-xl px-3 py-2
                                     text-xs text-white/90 placeholder-white/30 resize-none
                                     focus:outline-none focus:border-emerald-400/40 focus:ring-2 focus:ring-emerald-400/10
                                     disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                        />
                        <div className="flex items-center gap-1 pb-1">
                            <button
                                className="p-2 rounded-lg text-emerald-200/50 hover:text-emerald-200/80 hover:bg-emerald-500/10 transition-all"
                                title="Voice input (coming soon)"
                                disabled
                            >
                                <Mic className="w-4 h-4" />
                            </button>
                            {isProcessing ? (
                                <button
                                    onClick={handleCancel}
                                    className="p-2 rounded-lg bg-red-500/15 text-red-300 hover:bg-red-500/25 transition-all"
                                    title="Cancel"
                                >
                                    <StopCircle className="w-4 h-4" />
                                </button>
                            ) : (
                                <button
                                    onClick={handleSubmit}
                                    disabled={!taskInput.trim()}
                                    className="p-2 rounded-lg bg-emerald-500/20 text-emerald-200
                                             hover:bg-emerald-500/30 disabled:opacity-30 disabled:cursor-not-allowed
                                             transition-all"
                                    title="Run"
                                >
                                    <Send className="w-4 h-4" />
                                </button>
                            )}
                        </div>
                    </div>

                    <div className="mt-2 flex items-center justify-between text-[10px] text-emerald-200/40">
                        <div>Enter to run • Shift+Enter newline</div>
                        <div>Ctrl+Space toggle overlay</div>
                    </div>
                </div>

                {/* Footer */}
                <div className="px-5 py-3 flex justify-between items-center border-t border-emerald-500/15">
                    <div className="flex items-center gap-2">
                        <div className={`w-2 h-2 rounded-full ${isProcessing ? 'bg-emerald-400 animate-pulse' : 'bg-emerald-500'}`} />
                        <span className="text-[10px] font-semibold text-emerald-200/50 uppercase tracking-widest">
                            {isProcessing ? 'busy' : 'ready'}
                        </span>
                    </div>
                    <span className="text-[10px] text-emerald-200/40">terminal-ui</span>
                </div>
            </div>
        </div>
    );
}

export default App;
