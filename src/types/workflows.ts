export interface WorkflowRow {
    id: string;
    user_id: string;
    name: string;
    description: string | null;
    steps: unknown;
    trigger_type: string | null;
    trigger_value: string | null;
    created_at: string;
    last_run: string | null;
}

export interface WorkflowInsert {
    name: string;
    description?: string | null;
    steps: unknown;
    trigger_type?: string | null;
    trigger_value?: string | null;
}
