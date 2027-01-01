<?php
declare(strict_types=1);

// Public boundary: exact metadata schema only. Never return unvalidated JSON.
function agentKeys(object $row, array $keys): bool {
    $actual = array_keys(get_object_vars($row));
    sort($actual);
    sort($keys);
    return $actual === $keys;
}
function agentInt(mixed $v, int $min=0): bool {
    return is_int($v) && $v >= $min && $v <= 9007199254740991;
}
function agentRate(mixed $v): bool {
    return $v === null || ((is_int($v) || is_float($v)) && is_finite((float)$v) && $v >= 0 && $v <= 9007199254740991);
}
function agentId(mixed $v): bool {
    return is_string($v) && preg_match('/\A[0-9a-f]{32}\z/', $v) === 1;
}
function agentEnum(mixed $v, array $allowed): bool {
    return is_string($v) && in_array($v, $allowed, true);
}

function decodeAgentSnapshot(string $raw, int $nowMs): array {
    $unavailable = ['available'=>false];
    $agents = ['KUZ-AUDIT','KUZ-MINI','KUZ-CI'];
    $tools = ['add_numbers','multiply_numbers','get_public_audit','get_mini_kuzai_v86',
        'get_gogit_monitor','get_mini_kuzai_scientific_history','get_github_ci_status','get_kuzai_train_status','get_kuzai_train_live','get_mini_kuzai_v87_result','UNKNOWN'];
    try {
        if (strlen($raw) > 2097152) return $unavailable;
        $d = json_decode($raw, false, 32, JSON_THROW_ON_ERROR);
        if (!is_object($d) || !agentKeys($d,['schema_version','generated_ms','agents','tasks','history_limit_per_agent'])
            || $d->schema_version !== 1 || $d->agents !== $agents || $d->history_limit_per_agent !== 20
            || !agentInt($d->generated_ms,1) || !is_array($d->tasks) || count($d->tasks)>60) return $unavailable;
        $age = $nowMs - $d->generated_ms;
        if ($age < 0 || $age > 30000) return $unavailable;

        $counts = array_fill_keys($agents,0);
        $seen = [];
        foreach ($d->tasks as $t) {
            if (!is_object($t) || !agentKeys($t,['task_id','batch_id','agent_id','created_ms','finished_ms','status','requests','tools'])
                || !agentId($t->task_id) || isset($seen[$t->task_id])
                || !($t->batch_id === null || agentId($t->batch_id))
                || !agentEnum($t->agent_id,$agents) || ++$counts[$t->agent_id]>20
                || !agentInt($t->created_ms) || !agentEnum($t->status,['running','success','error'])
                || !($t->finished_ms === null || agentInt($t->finished_ms))
                || (($t->status === 'running') !== ($t->finished_ms === null))
                || !is_array($t->requests) || count($t->requests)>32
                || !is_array($t->tools) || count($t->tools)>64) return $unavailable;
            $seen[$t->task_id] = true;
            $turns = [];
            foreach ($t->requests as $r) {
                if (!is_object($r) || !agentKeys($r,['turn','started_ms','elapsed_ms','client_cpu_ms','status',
                    'prompt_tokens','completion_tokens','total_tokens','effective_output_tokens_s','prompt_tokens_s',
                    'generation_tokens_s','ttft_ms','first_visible_ms','transport'])
                    || !agentInt($r->turn,1) || isset($turns[$r->turn])
                    || !agentEnum($r->status,['ok','error']) || !agentEnum($r->transport,['json','sse'])) return $unavailable;
                $turns[$r->turn]=true;
                foreach (['started_ms','elapsed_ms','client_cpu_ms'] as $k)
                    if (!agentInt($r->$k)) return $unavailable;
                foreach (['prompt_tokens','completion_tokens','total_tokens','ttft_ms','first_visible_ms'] as $k)
                    if ($r->$k !== null && !agentInt($r->$k)) return $unavailable;
                foreach (['effective_output_tokens_s','prompt_tokens_s','generation_tokens_s'] as $k)
                    if (!agentRate($r->$k)) return $unavailable;
            }
            foreach ($t->tools as $x) {
                if (!is_object($x) || !agentKeys($x,['turn','tool_name','elapsed_ms','status'])
                    || !agentInt($x->turn,1) || !isset($turns[$x->turn])
                    || !agentEnum($x->tool_name,$tools) || !agentInt($x->elapsed_ms)
                    || !agentEnum($x->status,['accepted','rejected'])) return $unavailable;
            }
        }
        // All fields and values are now bounded, typed and allowlisted.
        return ['available'=>true,'age_ms'=>$age,'snapshot'=>json_decode($raw,true,32,JSON_THROW_ON_ERROR)];
    } catch (Throwable $e) { return $unavailable; }
}

function collectAgentMetrics(): array {
    $path = '/var/lib/kuzai-monitor-export/snapshot.json';
    try {
        $raw = @file_get_contents($path, false, null, 0, 2097153);
        if ($raw === false) return ['available'=>false];
        return decodeAgentSnapshot($raw,(int)floor(microtime(true)*1000));
    } catch (Throwable $e) { return ['available'=>false]; }
}
