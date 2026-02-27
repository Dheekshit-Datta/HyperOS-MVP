/**
 * HyperOS - AI Desktop Agent Frontend
 * A beautiful, transparent overlay UI for the vision-enabled AI agent
 */

import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
    Zap,
    Eye,
    Brain,
    PlayCircle,
    StopCircle,
    Mic,
    Settings,
    Send,
    Loader2,
    AlertCircle,
    CheckCircle2,
    Minimize2,
    X,
    Sparkles,
    Target,
    MousePointer2
} from 'lucide-react';

import { supabase } from './supabaseClient';
import type { WorkflowInsert, WorkflowRow } from './types/workflows';
import type { AuthChangeEvent, Session } from '@supabase/supabase-js';

// API configuration
const API_BASE = 'http://127.0.0.1:8000';

// Types
interface Step {
    id: number;
    phase: 'analyze' | 'plan' | 'execute' | 'complete';
    thinking: string;
    action: string;
    parameters?: Record<string, any>;
    timestamp: number;
    status: 'pending' | 'active' | 'done' | 'error';
}

// Phase icons and colors
const phaseConfig = {
    analyze: {
        icon: Eye,
        color: 'text-cyan-400',
        bg: 'bg-cyan-500/20',
        border: 'border-cyan-500/30',
        label: 'Analyzing Screen'
    },
    plan: {
        icon: Brain,
        color: 'text-purple-400',
        bg: 'bg-purple-500/20',
        border: 'border-purple-500/30',
        label: 'Planning Action'
    },
    execute: {
        icon: PlayCircle,
        color: 'text-green-400',
        bg: 'bg-green-500/20',
        border: 'border-green-500/30',
        label: 'Executing'
    },
    complete: {
        icon: CheckCircle2,
        color: 'text-emerald-400',
        bg: 'bg-emerald-500/20',
        border: 'border-emerald-500/30',
        label: 'Complete'
    }
};

function App() {
    // State
    const [taskInput, setTaskInput] = useState('');
    const [isProcessing, setIsProcessing] = useState(false);
    const [steps, setSteps] = useState<Step[]>([]);
    const [error, setError] = useState<string | null>(null);
    const [currentStatus, setCurrentStatus] = useState<string>('');

    const [settingsOpen, setSettingsOpen] = useState(false);
    const [authEmail, setAuthEmail] = useState('');
    const [authStatus, setAuthStatus] = useState<string | null>(null);
    const [sessionEmail, setSessionEmail] = useState<string | null>(null);

    const [cloudWorkflows, setCloudWorkflows] = useState<WorkflowRow[]>([]);
    const [cloudLoading, setCloudLoading] = useState(false);
    const [workflowName, setWorkflowName] = useState('');
    const [workflowDescription, setWorkflowDescription] = useState('');
    const [workflowStepsJson, setWorkflowStepsJson] = useState('["Example step"]');

    // Refs
    const scrollRef = useRef<HTMLDivElement>(null);
    const inputRef = useRef<HTMLTextAreaElement>(null);
    const containerRef = useRef<HTMLDivElement>(null);
    const lastInsideRef = useRef<boolean>(false);

    // Auto-scroll on new steps
    useEffect(() => {
        if (scrollRef.current) {
            scrollRef.current.scrollTo({
                top: scrollRef.current.scrollHeight,
                behavior: 'smooth'
            });
        }
    }, [steps]);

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

    // Supabase auth state
    useEffect(() => {
        let ignore = false;

        supabase.auth.getSession().then((res: { data: { session: Session | null }; error: Error | null }) => {
            if (ignore) return;
            if (res.error) {
                setAuthStatus(res.error.message);
                setSessionEmail(null);
                return;
            }
            setSessionEmail(res.data.session?.user?.email ?? null);
        });

        const { data: sub } = supabase.auth.onAuthStateChange((_event: AuthChangeEvent, session: Session | null) => {
            setSessionEmail(session?.user?.email ?? null);
        });

        return () => {
            ignore = true;
            sub.subscription.unsubscribe();
        };
    }, []);

    // Deep link auth callback handler: hyperos://auth-callback?code=...
    useEffect(() => {
        if (!window.hyperOS?.onAuthCallback) return;

        const off = window.hyperOS.onAuthCallback(async (url) => {
            try {
                const parsed = new URL(url);
                const code = parsed.searchParams.get('code');
                if (!code) return;
                const { error } = await supabase.auth.exchangeCodeForSession(code);
                if (error) throw error;
                setAuthStatus('Signed in');
            } catch (e) {
                const msg = e instanceof Error ? e.message : 'Auth callback failed';
                setAuthStatus(msg);
                setError(msg);
            }
        });

        return () => {
            off();
        };
    }, []);

    const sendMagicLink = useCallback(async () => {
        if (!authEmail.trim()) return;
        setAuthStatus('Sending magic link...');
        try {
            const { error } = await supabase.auth.signInWithOtp({
                email: authEmail.trim(),
                options: {
                    emailRedirectTo: 'hyperos://auth-callback',
                },
            });
            if (error) throw error;
            setAuthStatus('Check your email for the magic link');
        } catch (e) {
            const msg = e instanceof Error ? e.message : 'Failed to send magic link';
            setAuthStatus(msg);
            setError(msg);
        }
    }, [authEmail]);

    const signOut = useCallback(async () => {
        try {
            await supabase.auth.signOut();
            setAuthStatus('Signed out');
        } catch (e) {
            const msg = e instanceof Error ? e.message : 'Sign out failed';
            setAuthStatus(msg);
            setError(msg);
        }
    }, []);

    const loadCloudWorkflows = useCallback(async () => {
        if (!sessionEmail) {
            setError('Sign in to view cloud workflows');
            return;
        }
        setCloudLoading(true);
        try {
            const { data, error } = await supabase
                .from('workflows')
                .select('*')
                .order('created_at', { ascending: false });
            if (error) throw error;
            setCloudWorkflows((data ?? []) as WorkflowRow[]);
        } catch (e) {
            const msg = e instanceof Error ? e.message : 'Failed to load workflows';
            setError(msg);
        } finally {
            setCloudLoading(false);
        }
    }, [sessionEmail]);

    const createCloudWorkflow = useCallback(async () => {
        if (!sessionEmail) {
            setError('Sign in to create cloud workflows');
            return;
        }

        let steps: unknown;
        try {
            steps = JSON.parse(workflowStepsJson);
        } catch {
            setError('Steps must be valid JSON');
            return;
        }

        const payload: WorkflowInsert = {
            name: workflowName.trim(),
            description: workflowDescription.trim() || null,
            steps,
        };

        if (!payload.name) {
            setError('Workflow name is required');
            return;
        }

        setCloudLoading(true);
        try {
            const { error } = await supabase.from('workflows').insert(payload);
            if (error) throw error;
            setWorkflowName('');
            setWorkflowDescription('');
            setWorkflowStepsJson('["Example step"]');
            await loadCloudWorkflows();
        } catch (e) {
            const msg = e instanceof Error ? e.message : 'Failed to create workflow';
            setError(msg);
        } finally {
            setCloudLoading(false);
        }
    }, [sessionEmail, workflowName, workflowDescription, workflowStepsJson, loadCloudWorkflows]);

    // Submit task
    const handleSubmit = async () => {
        if (!taskInput.trim() || isProcessing) return;

        setIsProcessing(true);
        setSteps([]);
        setError(null);
        setCurrentStatus('Initializing agent...');

        try {
            const response = await fetch(`${API_BASE}/execute`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ task: taskInput.trim() })
            });

            if (!response.ok) {
                throw new Error(`Server error: ${response.status}`);
            }

            const data = await response.json();

            if (data.status === 'success') {
                // Convert history to steps if available
                if (data.history && data.history.length > 0) {
                    const steps: Step[] = data.history.map((item: any, idx: number) => ({
                        id: idx,
                        phase: 'execute' as const,
                        thinking: item.thinking || 'Processing...',
                        action: item.action || 'Completed',
                        parameters: item.parameters,
                        timestamp: Date.now(),
                        status: 'done' as const
                    }));
                    setSteps(steps);
                }
                setCurrentStatus(data.message || 'Task completed successfully');
            } else if (data.status === 'error') {
                throw new Error(data.message || 'Task failed');
            } else {
                setCurrentStatus(data.message || 'Processing...');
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
            // For now, just stop processing locally
            setIsProcessing(false);
            setCurrentStatus('Task cancelled');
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
        <div className="h-screen w-full relative overflow-hidden pointer-events-none select-none font-sans text-white">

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
                    <div className="flex items-center gap-3 px-5 py-3 bg-slate-900/90 backdrop-blur-xl rounded-full border border-white/10 shadow-2xl">
                        <div className="relative">
                            <div className="w-3 h-3 rounded-full bg-red-500 animate-pulse" />
                            <div className="absolute inset-0 w-3 h-3 rounded-full bg-red-500 animate-ping" />
                        </div>
                        <span className="text-sm font-medium text-white/80 uppercase tracking-wider">
                            Agent Active
                        </span>
                    </div>
                </div>
            )}

            {/* Main UI Container */}
            <div
                ref={containerRef}
                className="absolute right-6 top-1/2 -translate-y-1/2 w-[420px] h-[720px] 
                           bg-gradient-to-b from-slate-900/95 via-slate-900/90 to-slate-950/95
                           backdrop-blur-2xl border border-white/10 rounded-3xl 
                           shadow-[0_0_80px_rgba(0,0,0,0.8),0_0_40px_rgba(99,102,241,0.1)]
                           flex flex-col overflow-hidden pointer-events-auto
                           animate-slide-in ring-1 ring-white/5"
            >
                {/* Header */}
                <div className="px-6 py-5 flex items-center justify-between bg-gradient-to-r from-white/5 to-transparent border-b border-white/5">
                    <div className="flex items-center gap-3">
                        <div className="relative">
                            <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-indigo-500 via-purple-500 to-pink-500 flex items-center justify-center shadow-lg shadow-purple-500/30">
                                <Zap className="w-6 h-6 text-white" />
                            </div>
                            <div className="absolute -bottom-0.5 -right-0.5 w-4 h-4 rounded-full bg-emerald-500 border-2 border-slate-900 flex items-center justify-center">
                                <div className="w-2 h-2 rounded-full bg-emerald-300 animate-pulse" />
                            </div>
                        </div>
                        <div>
                            <h1 className="font-bold text-lg tracking-tight bg-gradient-to-r from-white to-white/70 bg-clip-text text-transparent">
                                HyperOS
                            </h1>
                            <p className="text-[10px] text-white/40 font-semibold uppercase tracking-[0.2em]">
                                Vision AI Agent
                            </p>
                        </div>
                    </div>
                    <div className="flex items-center gap-2">
                        <button
                            onClick={() => setSettingsOpen(true)}
                            className="p-2.5 rounded-xl hover:bg-white/5 transition-colors group"
                        >
                            <Settings className="w-5 h-5 text-white/40 group-hover:text-white/60 transition-colors" />
                        </button>
                        <button
                            onClick={() => window.hyperOS?.hideWindow()}
                            className="p-2.5 rounded-xl hover:bg-white/5 transition-colors group"
                        >
                            <Minimize2 className="w-5 h-5 text-white/40 group-hover:text-white/60 transition-colors" />
                        </button>
                    </div>
                </div>

                {/* Settings Modal */}
                {settingsOpen && (
                    <div className="absolute inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-6">
                        <div className="w-full max-w-md bg-slate-950/90 border border-white/10 rounded-2xl shadow-2xl overflow-hidden">
                            <div className="px-5 py-4 flex items-center justify-between border-b border-white/10">
                                <div>
                                    <div className="text-sm font-semibold text-white/90">Settings</div>
                                    <div className="text-[11px] text-white/40">Supabase login + cloud workflows</div>
                                </div>
                                <button
                                    onClick={() => setSettingsOpen(false)}
                                    className="p-2 rounded-lg hover:bg-white/5 transition-colors"
                                    aria-label="Close"
                                >
                                    <X className="w-4 h-4 text-white/60" />
                                </button>
                            </div>

                            <div className="p-5 space-y-5">
                                <div className="space-y-3">
                                    <div className="text-xs font-semibold text-white/70 uppercase tracking-wider">Account</div>
                                    {sessionEmail ? (
                                        <div className="space-y-3">
                                            <div className="text-sm text-white/70">Signed in as</div>
                                            <div className="text-sm font-medium text-white/90 break-all">{sessionEmail}</div>
                                            <button
                                                onClick={signOut}
                                                className="w-full py-2.5 rounded-xl bg-white/10 hover:bg-white/15 transition-colors text-sm text-white/80"
                                            >
                                                Sign out
                                            </button>
                                        </div>
                                    ) : (
                                        <div className="space-y-3">
                                            <input
                                                value={authEmail}
                                                onChange={(e: React.ChangeEvent<HTMLInputElement>) => setAuthEmail(e.target.value)}
                                                placeholder="you@example.com"
                                                className="w-full bg-white/5 border border-white/10 rounded-xl px-4 py-3 text-sm text-white placeholder-white/30 focus:outline-none focus:border-indigo-500/50"
                                            />
                                            <button
                                                onClick={sendMagicLink}
                                                className="w-full py-2.5 rounded-xl bg-indigo-500 hover:bg-indigo-600 transition-colors text-sm text-white"
                                            >
                                                Send magic link
                                            </button>
                                        </div>
                                    )}
                                    {authStatus && <div className="text-[11px] text-white/40">{authStatus}</div>}
                                </div>

                                <div className="space-y-3">
                                    <div className="flex items-center justify-between">
                                        <div className="text-xs font-semibold text-white/70 uppercase tracking-wider">Cloud Workflows</div>
                                        <button
                                            onClick={loadCloudWorkflows}
                                            disabled={cloudLoading}
                                            className="text-[11px] px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/15 disabled:opacity-50 transition-colors"
                                        >
                                            Refresh
                                        </button>
                                    </div>

                                    <div className="space-y-2">
                                        <input
                                            value={workflowName}
                                            onChange={(e: React.ChangeEvent<HTMLInputElement>) => setWorkflowName(e.target.value)}
                                            placeholder="Workflow name"
                                            className="w-full bg-white/5 border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white placeholder-white/30 focus:outline-none focus:border-indigo-500/50"
                                        />
                                        <input
                                            value={workflowDescription}
                                            onChange={(e: React.ChangeEvent<HTMLInputElement>) => setWorkflowDescription(e.target.value)}
                                            placeholder="Description (optional)"
                                            className="w-full bg-white/5 border border-white/10 rounded-xl px-4 py-2.5 text-sm text-white placeholder-white/30 focus:outline-none focus:border-indigo-500/50"
                                        />
                                        <textarea
                                            value={workflowStepsJson}
                                            onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) => setWorkflowStepsJson(e.target.value)}
                                            rows={3}
                                            placeholder='Steps JSON (e.g. ["Open Notepad","Type Hello"])'
                                            className="w-full bg-white/5 border border-white/10 rounded-xl px-4 py-2.5 text-xs font-mono text-white/80 placeholder-white/30 focus:outline-none focus:border-indigo-500/50 resize-none"
                                        />
                                        <button
                                            onClick={createCloudWorkflow}
                                            disabled={cloudLoading}
                                            className="w-full py-2.5 rounded-xl bg-emerald-500/80 hover:bg-emerald-500 transition-colors text-sm text-white disabled:opacity-50"
                                        >
                                            Create workflow in cloud
                                        </button>
                                    </div>

                                    <div className="max-h-40 overflow-auto rounded-xl border border-white/10 bg-black/20">
                                        {cloudLoading ? (
                                            <div className="p-3 text-sm text-white/50">Loading...</div>
                                        ) : cloudWorkflows.length === 0 ? (
                                            <div className="p-3 text-sm text-white/40">No cloud workflows yet</div>
                                        ) : (
                                            <div className="divide-y divide-white/5">
                                                {cloudWorkflows.map((wf: WorkflowRow) => (
                                                    <div key={wf.id} className="p-3">
                                                        <div className="text-sm font-medium text-white/80">{wf.name}</div>
                                                        {wf.description && <div className="text-[11px] text-white/40">{wf.description}</div>}
                                                    </div>
                                                ))}
                                            </div>
                                        )}
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                )}

                {/* Steps Display */}
                <div ref={scrollRef} className="flex-1 overflow-y-auto p-5 space-y-4 scrollbar-hide">
                    {steps.length === 0 && !isProcessing && (
                        <div className="h-full flex flex-col items-center justify-center text-center space-y-5 opacity-60">
                            <div className="relative">
                                <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-indigo-500/20 to-purple-500/20 flex items-center justify-center border border-white/10">
                                    <Sparkles className="w-9 h-9 text-indigo-400" />
                                </div>
                                <div className="absolute -top-1 -right-1 w-6 h-6 rounded-full bg-indigo-500/30 flex items-center justify-center">
                                    <MousePointer2 className="w-3 h-3 text-indigo-300" />
                                </div>
                            </div>
                            <div>
                                <h2 className="text-lg font-semibold mb-2 text-white/80">Ready to Assist</h2>
                                <p className="text-sm text-white/40 max-w-[220px] mx-auto leading-relaxed">
                                    Describe a task and I'll analyze the screen, plan actions, and execute them for you.
                                </p>
                            </div>
                            <div className="flex items-center gap-6 text-xs text-white/30">
                                <div className="flex items-center gap-2">
                                    <Eye className="w-4 h-4" />
                                    <span>See</span>
                                </div>
                                <div className="flex items-center gap-2">
                                    <Brain className="w-4 h-4" />
                                    <span>Think</span>
                                </div>
                                <div className="flex items-center gap-2">
                                    <Target className="w-4 h-4" />
                                    <span>Act</span>
                                </div>
                            </div>
                        </div>
                    )}

                    {steps.map((step, idx) => {
                        const config = phaseConfig[step.phase];
                        const Icon = config.icon;

                        return (
                            <div
                                key={step.id}
                                className="animate-slide-up"
                                style={{ animationDelay: `${Math.min(idx * 50, 500)}ms` }}
                            >
                                {/* Step Number */}
                                <div className="flex items-center gap-3 mb-3">
                                    <div className="w-7 h-7 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center text-xs font-bold text-indigo-400">
                                        {idx + 1}
                                    </div>
                                    <div className="h-px flex-1 bg-gradient-to-r from-white/10 to-transparent" />
                                </div>

                                {/* Step Card */}
                                <div className={`relative p-4 rounded-xl ${config.bg} border ${config.border} transition-all hover:border-opacity-50`}>
                                    {/* Phase Header */}
                                    <div className="flex items-center gap-2 mb-3">
                                        <Icon className={`w-4 h-4 ${config.color}`} />
                                        <span className={`text-xs font-bold uppercase tracking-wider ${config.color}`}>
                                            {config.label}
                                        </span>
                                        {step.status === 'done' && (
                                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 ml-auto" />
                                        )}
                                    </div>

                                    {/* Thinking */}
                                    {step.thinking && (
                                        <p className="text-sm text-white/70 leading-relaxed mb-3">
                                            {step.thinking}
                                        </p>
                                    )}

                                    {/* Action */}
                                    {step.action && step.action !== 'done' && (
                                        <div className="flex items-center gap-2 p-2.5 bg-black/30 rounded-lg">
                                            <div className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
                                            <code className="text-xs font-mono text-white/80">
                                                {step.action.toUpperCase()}
                                                {step.parameters && (
                                                    <span className="text-white/50">
                                                        ({Object.values(step.parameters).slice(0, 2).join(', ')})
                                                    </span>
                                                )}
                                            </code>
                                        </div>
                                    )}
                                </div>
                            </div>
                        );
                    })}

                    {/* Processing Indicator */}
                    {isProcessing && (
                        <div className="flex items-center gap-3 p-4 bg-white/5 rounded-xl border border-white/10 animate-pulse">
                            <Loader2 className="w-5 h-5 text-indigo-400 animate-spin" />
                            <span className="text-sm text-white/60">{currentStatus || 'Processing...'}</span>
                        </div>
                    )}
                </div>

                {/* Input Area */}
                <div className="p-5 bg-gradient-to-t from-black/40 to-transparent border-t border-white/5">
                    <div className="relative group">
                        <textarea
                            ref={inputRef}
                            value={taskInput}
                            onChange={(e) => setTaskInput(e.target.value)}
                            onKeyDown={handleKeyDown}
                            placeholder="What would you like me to do?"
                            rows={2}
                            disabled={isProcessing}
                            className="w-full bg-white/5 border border-white/10 rounded-2xl px-5 py-4 pr-24
                                     text-sm text-white placeholder-white/30 resize-none
                                     focus:outline-none focus:border-indigo-500/50 focus:ring-2 focus:ring-indigo-500/20
                                     disabled:opacity-50 disabled:cursor-not-allowed
                                     transition-all duration-200"
                        />
                        <div className="absolute right-2 top-1/2 -translate-y-1/2 flex items-center gap-1">
                            <button
                                className="p-2.5 rounded-xl text-white/30 hover:text-white/50 hover:bg-white/5 transition-all"
                                title="Voice input"
                            >
                                <Mic className="w-5 h-5" />
                            </button>
                            {isProcessing ? (
                                <button
                                    onClick={handleCancel}
                                    className="p-2.5 rounded-xl bg-red-500/20 text-red-400 hover:bg-red-500/30 transition-all"
                                    title="Cancel"
                                >
                                    <StopCircle className="w-5 h-5" />
                                </button>
                            ) : (
                                <button
                                    onClick={handleSubmit}
                                    disabled={!taskInput.trim()}
                                    className="p-2.5 rounded-xl bg-indigo-500 text-white 
                                             hover:bg-indigo-600 disabled:opacity-30 disabled:cursor-not-allowed
                                             shadow-lg shadow-indigo-500/30 hover:shadow-indigo-500/50
                                             hover:scale-105 active:scale-95 transition-all"
                                    title="Execute task"
                                >
                                    <Send className="w-5 h-5" />
                                </button>
                            )}
                        </div>
                    </div>

                    {/* Keyboard hint */}
                    <p className="text-center text-[10px] text-white/20 mt-3">
                        Press <kbd className="px-1.5 py-0.5 bg-white/10 rounded text-white/40">Enter</kbd> to send • <kbd className="px-1.5 py-0.5 bg-white/10 rounded text-white/40">Ctrl+Space</kbd> to toggle
                    </p>
                </div>

                {/* Footer */}
                <div className="px-6 py-3 flex justify-between items-center border-t border-white/5">
                    <div className="flex items-center gap-2">
                        <div className={`w-2 h-2 rounded-full ${isProcessing ? 'bg-amber-500 animate-pulse' : 'bg-emerald-500'}`} />
                        <span className="text-[10px] font-medium text-white/30 uppercase tracking-widest">
                            {isProcessing ? 'Working' : 'Ready'}
                        </span>
                    </div>
                    <span className="text-[10px] text-white/20">v1.1.0</span>
                </div>
            </div>
        </div>
    );
}

export default App;
