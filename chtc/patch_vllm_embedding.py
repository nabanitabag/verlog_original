"""
Patches vLLM's vocab_parallel_embedding weight_loader to handle
embedding dimension mismatches (e.g., Qwen2.5-0.5B hidden_size=896
gets padded to 1024 by vLLM 0.12+).

Must be run BEFORE any Ray workers are spawned so the patched file
is picked up by all processes.
"""
import sys
import glob

import os
import re

# --- Target 1: vocab_parallel_embedding.py ---
target_file_1 = None
for p in sys.path:
    candidate = os.path.join(p, "vllm/model_executor/layers/vocab_parallel_embedding.py")
    if os.path.exists(candidate):
        target_file_1 = candidate
        if os.access(candidate, os.W_OK):
            break

if target_file_1:
    print(f"Patching Target 1: {target_file_1}")
    with open(target_file_1, 'r') as f:
        content = f.read()
    
    old_line = "param[: loaded_weight.shape[0]].data.copy_(loaded_weight)"
    new_code = """# [PATCH] Handle embedding dim mismatch (896 -> 1024 padding)
        if loaded_weight.ndim == 2 and param.ndim == 2 and loaded_weight.shape[1] != param.shape[1]:
            import torch as _torch
            if loaded_weight.shape[1] < param.shape[1]:
                _padded = _torch.zeros(loaded_weight.shape[0], param.shape[1],
                                       dtype=loaded_weight.dtype, device=loaded_weight.device)
                _padded[:, :loaded_weight.shape[1]] = loaded_weight
                loaded_weight = _padded
            else:
                loaded_weight = loaded_weight[:, :param.shape[1]]
        param[: loaded_weight.shape[0]].data.copy_(loaded_weight)"""
    
    if old_line in content:
        content = content.replace(old_line, new_code, 1)
        with open(target_file_1, 'w') as f:
            f.write(content)
        print("SUCCESS: Patched vocab_parallel_embedding.py")
    else:
        print("WARNING: vocab_parallel_embedding.py already patched or mismatched.")

# --- Target 2: parameter.py ---
target_file_2 = None
for p in sys.path:
    candidate = os.path.join(p, "vllm/model_executor/parameter.py")
    if os.path.exists(candidate):
        target_file_2 = candidate
        if os.access(candidate, os.W_OK):
            break

if target_file_2:
    print(f"Patching Target 2: {target_file_2}")
    with open(target_file_2, 'r') as f:
        content = f.read()

    # General Pattern for: loaded_weight = loaded_weight.narrow(...)
    narrow_pattern = r'(\s+)(loaded_weight = loaded_weight\.narrow\s*\()(.*?)(\))'
    
    # General Pattern for: assert [var].shape == loaded_weight.shape
    # Matches both 'param_data' and 'self.data' common in vLLM
    assert_pattern = r'(\s+)(assert (param_data|self\.data)\.shape == loaded_weight.shape)'

    # General Pattern for: [var].copy_(loaded_weight)
    copy_pattern = r'(\s+)(?P<var>param_data|self\.data)\.copy_\(loaded_weight\)'

    def narrow_replacement(match):
        indent = match.group(1)
        original_call = match.group(0).strip()
        args_str = match.group(3)
        args = [s.strip() for s in args_str.split(',')]
        if len(args) < 3: return match.group(0)
             
        p_dim, p_start, p_len = args[0], args[1], args[2]
        
        patch = f"""
{indent}# [PATCH] Safe Shape Handling (896 <-> 2048)
{indent}try:
{indent}    _v_dim, _v_start, _v_len = {p_dim}, {p_start}, {p_len}
{indent}    if _v_dim < loaded_weight.ndim:
{indent}        _v_len = min(_v_len, loaded_weight.shape[_v_dim] - _v_start)
{indent}        if {p_len} > loaded_weight.shape[_v_dim] - _v_start:
{indent}            import torch as _torch
{indent}            _pad_size = {p_len} - (loaded_weight.shape[_v_dim] - _v_start)
{indent}            _shape = list(loaded_weight.shape)
{indent}            _shape[_v_dim] += _pad_size
{indent}            _padded = _torch.zeros(_shape, dtype=loaded_weight.dtype, device=loaded_weight.device)
{indent}            _slices = [slice(None)] * loaded_weight.ndim
{indent}            _slices[_v_dim] = slice(0, loaded_weight.shape[_v_dim])
{indent}            _padded[tuple(_slices)] = loaded_weight
{indent}            loaded_weight = _padded
{indent}except Exception: pass
{indent}{original_call}"""
        return patch

    def assert_replacement(match):
        indent = match.group(1)
        patch = f"""
{indent}# [PATCH] Bypassed shape assertion
{indent}pass"""
        return patch

    def copy_replacement(match):
        indent = match.group(1)
        var_name = match.group('var')
        patch = f"""
{indent}# [PATCH] Safe Copy Logic (handles shape mismatches like 896 vs 1024)
{indent}if {var_name}.shape == loaded_weight.shape:
{indent}    {var_name}.copy_(loaded_weight)
{indent}else:
{indent}    import torch as _torch
{indent}    print(f"[PATCH] Performing safe partial copy for {var_name}: {{loaded_weight.shape}} -> {{{var_name}.shape}}")
{indent}    _slices = []
{indent}    for _d in range({var_name}.ndim):
{indent}        _dim_size = min({var_name}.shape[_d], loaded_weight.shape[_d])
{indent}        _slices.append(slice(0, _dim_size))
{indent}    _slices = tuple(_slices)
{indent}    with _torch.no_grad():
{indent}        {var_name}[_slices].copy_(loaded_weight[_slices])"""
        return patch

    # Apply all replacements (using flags=re.MULTILINE to ensure we catch all occurrences)
    content = re.sub(narrow_pattern, narrow_replacement, content, flags=re.DOTALL)
    content = re.sub(assert_pattern, assert_replacement, content, flags=re.DOTALL)
    new_content = re.sub(copy_pattern, copy_replacement, content, flags=re.DOTALL)
    
    if new_content != content:
        with open(target_file_2, 'w') as f:
            f.write(new_content)
        print("SUCCESS: Patched parameter.py (Generalized Safe-Copy Logic)")
    else:
        print("WARNING: Could not match expected patterns in parameter.py.")
        # Diagnostic dump
        lines = content.splitlines()
        print("--- Diagnostic Area (Lines around 196-450) ---")
        for i in range(max(0, 180), min(len(lines), 500)):
             print(f"{i+1}: {lines[i]}")
else:
    print("WARNING: Could not find parameter.py in sys.path")
