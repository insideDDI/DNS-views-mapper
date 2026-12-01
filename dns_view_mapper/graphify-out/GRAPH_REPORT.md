# Graph Report - dns_view_mapper  (2026-12-01)

## Corpus Check
- 75 files · ~50,079 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 24 file(s) not represented in the graph (top: .csv 10, .zip 7, (none) 2)
- WARNING: 24 of 99 files seen (24%) have no supported extractor and are missing from this graph entirely. It may look complete while representing only part of the codebase.

## Summary
- 972 nodes · 1475 edges · 96 communities (87 shown, 9 thin omitted)
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 88 edges (avg confidence: 0.86)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Spec Quality Gates
- Git Auto-Commit Python
- Alembic Migrations
- Constitution and Checklists
- Structured Logging
- Speckit Workflow File
- Git Extension Manifest
- Speckit Bash Helpers
- Feature Branch Bash
- IPAM Dump Dependencies
- Feature Branch PowerShell
- Config Loader Views
- Mapper CLI Entry
- DNS Server View Models
- Git Remote Validation
- Microsoft Zone Loader
- ACL Address Mapping
- Feature Branch Docs
- Repo Initialization
- View Network Models
- After Analyze Hook
- After Checklist Hook
- After Clarify Hook
- After Constitution Hook
- After Implement Hook
- After Plan Hook
- After Specify Hook
- After Tasks Hook
- After Issues Hook
- Before Analyze Hook
- Before Checklist Hook
- Before Clarify Hook
- Before Constitution Hook
- Before Implement Hook
- Before Plan Hook
- Before Specify Hook
- Before Tasks Hook
- Before Issues Hook
- Extension Hook Registry
- Server IP Addresses
- Extension Settings
- Git Config Template
- Template After Analyze
- Manifest After Analyze
- Manifest After Checklist
- Manifest After Clarify
- Manifest After Constitution
- Manifest After Implement
- Manifest After Plan
- Manifest After Specify
- Manifest After Tasks
- Manifest After Issues
- Manifest Before Analyze
- Manifest Before Checklist
- Manifest Before Clarify
- Manifest Before Implement
- Manifest Before Plan
- Manifest Before Tasks
- Manifest Before Issues
- Git Config Branch Settings
- Config After Analyze
- Auto-Commit Scripts
- PowerShell Git Helpers
- Zone IP Addresses
- Template After Checklist
- Template After Clarify
- Template After Constitution
- Template After Implement
- Template After Plan
- Template After Specify
- Template After Tasks
- Template After Issues
- Template Before Analyze
- Template Before Checklist
- Template Before Clarify
- Template Before Implement
- Template Before Plan
- Template Before Tasks
- Template Before Issues
- Config After Checklist
- Config After Clarify
- Config After Constitution
- Config After Implement
- Config After Plan
- Config After Specify
- Config After Tasks
- Config After Issues
- Config Before Analyze
- Config Before Checklist
- Config Before Clarify
- Config Before Implement
- Config Before Plan
- Config Before Tasks
- Config Before Issues

## God Nodes (most connected - your core abstractions)
1. `ConfigLoader` - 28 edges
2. `main()` - 22 edges
3. `MSConfigLoader` - 21 edges
4. `hooks` - 19 edges
5. `hooks` - 19 edges
6. `speckit-implement` - 19 edges
7. `speckit-tasks` - 19 edges
8. `auto_commit` - 18 edges
9. `auto_commit` - 18 edges
10. `speckit-specify` - 17 edges

## Surprising Connections (you probably didn't know these)
- `graphviz 0.20.1` --semantically_similar_to--> `Mermaid Flowchart Template`  [INFERRED] [semantically similar]
  requirements.txt → templates/base.html
- `ExcelWrapper` --uses--> `ZoneIPAddress`  [INFERRED]
  reports/excel_wrapper.py → models.py
- `ExcelWrapper` --uses--> `Zone`  [INFERRED]
  reports/excel_wrapper.py → models.py
- `TestLoadConfig` --uses--> `ConfigLoader`  [INFERRED]
  tests/test_main.py → main.py
- `ExcelWrapper` --uses--> `DnsServer`  [INFERRED]
  reports/excel_wrapper.py → models.py

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Spec-Driven Delivery Pipeline** — _grok_skills_speckit_specify_skill_speckit_specify, _grok_skills_speckit_plan_skill_speckit_plan, _grok_skills_speckit_tasks_skill_speckit_tasks, _grok_skills_speckit_implement_skill_speckit_implement, _grok_skills_speckit_converge_skill_speckit_converge [EXTRACTED 1.00]
- **Git Extension Commands** — _grok_skills_speckit_git_commit_skill_speckit_git_commit, _grok_skills_speckit_git_feature_skill_speckit_git_feature, _grok_skills_speckit_git_initialize_skill_speckit_git_initialize, _grok_skills_speckit_git_remote_skill_speckit_git_remote, _grok_skills_speckit_git_validate_skill_speckit_git_validate [INFERRED 0.85]
- **Requirements Quality Gates** — _grok_skills_speckit_checklist_skill_speckit_checklist, _grok_skills_speckit_clarify_skill_speckit_clarify, _grok_skills_speckit_analyze_skill_speckit_analyze, _grok_skills_speckit_specify_skill_spec_quality_checklist [INFERRED 0.75]
- **Spec Kit Git extension commands** — _specify_extensions_git_readme_git_branching_workflow, _specify_extensions_git_commands_speckit_git_initialize_initialize_repo, _specify_extensions_git_commands_speckit_git_feature_create_feature_branch, _specify_extensions_git_commands_speckit_git_validate_validate_branch, _specify_extensions_git_commands_speckit_git_remote_detect_remote, _specify_extensions_git_commands_speckit_git_commit_auto_commit_command [EXTRACTED 1.00]
- **Spec Kit feature planning artifacts** — _specify_templates_spec_template_feature_specification, _specify_templates_plan_template_implementation_plan, _specify_templates_plan_template_constitution_check, _specify_templates_plan_template_phase0_research, _specify_templates_plan_template_phase1_design, _specify_templates_tasks_template_tasks_template [EXTRACTED 1.00]
- **Feature branch naming scheme** — _specify_extensions_git_readme_branch_numbering, _specify_extensions_git_readme_branch_template, _specify_extensions_git_readme_branch_prefix, _specify_extensions_git_commands_speckit_git_feature_numbering_resolution, _specify_extensions_git_commands_speckit_git_feature_git_branch_name, _specify_extensions_git_commands_speckit_git_validate_sequential_marker, _specify_extensions_git_commands_speckit_git_validate_timestamp_marker [INFERRED 0.85]

## Communities (96 total, 9 thin omitted)

### Community 0 - "Spec Quality Gates"
Cohesion: 0.06
Nodes (75): check-prerequisites.sh, Detection Passes, Requirements Inventory, Analysis Severity Heuristic, Specification Analysis Report, speckit-analyze, CHK Item Format, Requirements Quality Dimensions (+67 more)

### Community 1 - "Git Auto-Commit Python"
Cohesion: 0.07
Nodes (37): _find_project_root(), main(), _parse_auto_commit_config(), _strip_quotes(), _value_after_colon(), Args, branch_token(), _byte_length() (+29 more)

### Community 2 - "Alembic Migrations"
Cohesion: 0.05
Nodes (9): run_migrations_offline(), run_migrations_online(), Network, Settings, Config, yaml_config_settings_source(), IpamDbMerge, main() (+1 more)

### Community 3 - "Constitution and Checklists"
Cohesion: 0.08
Nodes (31): Feature Branch Creation, Constitution Core Principles, Constitution Governance, Project Constitution, Checklist Template, CHK Item Numbering, /speckit-checklist, Constitution Template (+23 more)

### Community 4 - "Structured Logging"
Cohesion: 0.07
Nodes (5): configure(), EdgeTest, GraphTest, NodeTest, TestBindDataLoader

### Community 5 - "Speckit Workflow File"
Cohesion: 0.06
Nodes (34): args, inputs, integration, scope, spec, default, prompt, type (+26 more)

### Community 6 - "Git Extension Manifest"
Cohesion: 0.06
Nodes (31): description, file, name, config, defaults, description, name, required (+23 more)

### Community 7 - "Speckit Bash Helpers"
Cohesion: 0.15
Nodes (24): check-prerequisites.sh script, check_dir(), check_file(), find_specify_root(), format_speckit_command(), get_current_branch(), get_feature_paths(), get_invoke_separator() (+16 more)

### Community 8 - "Feature Branch Bash"
Cohesion: 0.16
Nodes (24): branch_scope_prefix(), branch_token(), build_branch_name(), _byte_length(), check_existing_branches(), clean_branch_name(), extract_feature_num_from_branch(), _extract_highest_number() (+16 more)

### Community 9 - "IPAM Dump Dependencies"
Cohesion: 0.12
Nodes (23): IPAM config.yaml, Table-Prefix CSV Export, IPAM Database Dump Script, Python 3.11 Requirement, Alembic 1.10.4, azure-devops 7.1.0b1, bind9-parser 0.9.8, graphviz 0.20.1 (+15 more)

### Community 10 - "Feature Branch PowerShell"
Cohesion: 0.14
Nodes (15): ConvertTo-BranchToken(), ConvertTo-CleanBranchName(), Expand-BranchTemplate(), Get-AppToken(), Get-BranchName(), Get-BranchScopePrefix(), Get-GitAuthorToken(), Get-HighestNumberFromBranches() (+7 more)

### Community 12 - "Mapper CLI Entry"
Cohesion: 0.12
Nodes (3): IPType, Zone, ZoneType

### Community 13 - "DNS Server View Models"
Cohesion: 0.14
Nodes (5): DnsServer, DnsView, _csv_first_element(), ExcelWrapper, main()

### Community 14 - "Git Remote Validation"
Cohesion: 0.19
Nodes (15): speckit.git.commit, speckit.git.remote, GitHub Remote URL Formats, Sequential Feature Marker, SPECIFY_FEATURE Fallback, Timestamp Feature Marker, speckit.git.validate, Auto-Commit Configuration (+7 more)

### Community 17 - "Feature Branch Docs"
Cohesion: 0.24
Nodes (10): BRANCH_NAME and FEATURE_NUM, speckit.git.feature, create-new-feature-branch.sh, GIT_BRANCH_NAME Override, init-options.json Feature Numbering, Branch Numbering Resolution Order, __SPECKIT_COMMAND_SPECIFY__, specs/ Directory Check (+2 more)

### Community 18 - "Repo Initialization"
Cohesion: 0.31
Nodes (6): Fallback git init Commit, speckit.git.initialize, Init Commit Message, Repository Initialization, _find_project_root(), initialize-repo.sh script

### Community 20 - "After Analyze Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 21 - "After Checklist Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 22 - "After Clarify Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 23 - "After Constitution Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 24 - "After Implement Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 25 - "After Plan Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 26 - "After Specify Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 27 - "After Tasks Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 28 - "After Issues Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 29 - "Before Analyze Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 30 - "Before Checklist Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 31 - "Before Clarify Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 32 - "Before Constitution Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 33 - "Before Implement Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 34 - "Before Plan Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 35 - "Before Specify Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 36 - "Before Tasks Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 37 - "Before Issues Hook"
Cohesion: 0.22
Nodes (9): command, condition, description, enabled, extension, optional, priority, prompt (+1 more)

### Community 38 - "Extension Hook Registry"
Cohesion: 0.22
Nodes (9): command, description, optional, command, description, optional, hooks, before_constitution (+1 more)

### Community 40 - "Extension Settings"
Cohesion: 0.40
Nodes (4): hooks, installed, settings, auto_execute_hooks

### Community 41 - "Git Config Template"
Cohesion: 0.40
Nodes (4): branch_numbering, branch_prefix, branch_template, init_commit_message

### Community 42 - "Template After Analyze"
Cohesion: 0.40
Nodes (5): enabled, message, auto_commit, after_analyze, default

### Community 43 - "Manifest After Analyze"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, after_analyze

### Community 44 - "Manifest After Checklist"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, after_checklist

### Community 45 - "Manifest After Clarify"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, after_clarify

### Community 46 - "Manifest After Constitution"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, after_constitution

### Community 47 - "Manifest After Implement"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, after_implement

### Community 48 - "Manifest After Plan"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, after_plan

### Community 49 - "Manifest After Specify"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, after_specify

### Community 50 - "Manifest After Tasks"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, after_tasks

### Community 51 - "Manifest After Issues"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, after_taskstoissues

### Community 52 - "Manifest Before Analyze"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, before_analyze

### Community 53 - "Manifest Before Checklist"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, before_checklist

### Community 54 - "Manifest Before Clarify"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, before_clarify

### Community 55 - "Manifest Before Implement"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, before_implement

### Community 56 - "Manifest Before Plan"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, before_plan

### Community 57 - "Manifest Before Tasks"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, before_tasks

### Community 58 - "Manifest Before Issues"
Cohesion: 0.40
Nodes (5): command, description, optional, prompt, before_taskstoissues

### Community 59 - "Git Config Branch Settings"
Cohesion: 0.40
Nodes (4): branch_numbering, branch_prefix, branch_template, init_commit_message

### Community 60 - "Config After Analyze"
Cohesion: 0.40
Nodes (5): enabled, message, auto_commit, after_analyze, default

### Community 62 - "PowerShell Git Helpers"
Cohesion: 0.67
Nodes (3): Get-SpecKitEffectiveBranchName(), Test-FeatureBranch(), Test-HasGit()

### Community 64 - "Template After Checklist"
Cohesion: 0.67
Nodes (3): enabled, message, after_checklist

### Community 65 - "Template After Clarify"
Cohesion: 0.67
Nodes (3): enabled, message, after_clarify

### Community 66 - "Template After Constitution"
Cohesion: 0.67
Nodes (3): enabled, message, after_constitution

### Community 67 - "Template After Implement"
Cohesion: 0.67
Nodes (3): enabled, message, after_implement

### Community 68 - "Template After Plan"
Cohesion: 0.67
Nodes (3): enabled, message, after_plan

### Community 69 - "Template After Specify"
Cohesion: 0.67
Nodes (3): enabled, message, after_specify

### Community 70 - "Template After Tasks"
Cohesion: 0.67
Nodes (3): enabled, message, after_tasks

### Community 71 - "Template After Issues"
Cohesion: 0.67
Nodes (3): enabled, message, after_taskstoissues

### Community 72 - "Template Before Analyze"
Cohesion: 0.67
Nodes (3): before_analyze, enabled, message

### Community 73 - "Template Before Checklist"
Cohesion: 0.67
Nodes (3): before_checklist, enabled, message

### Community 74 - "Template Before Clarify"
Cohesion: 0.67
Nodes (3): before_clarify, enabled, message

### Community 75 - "Template Before Implement"
Cohesion: 0.67
Nodes (3): before_implement, enabled, message

### Community 76 - "Template Before Plan"
Cohesion: 0.67
Nodes (3): before_plan, enabled, message

### Community 77 - "Template Before Tasks"
Cohesion: 0.67
Nodes (3): before_tasks, enabled, message

### Community 78 - "Template Before Issues"
Cohesion: 0.67
Nodes (3): before_taskstoissues, enabled, message

### Community 79 - "Config After Checklist"
Cohesion: 0.67
Nodes (3): enabled, message, after_checklist

### Community 80 - "Config After Clarify"
Cohesion: 0.67
Nodes (3): enabled, message, after_clarify

### Community 81 - "Config After Constitution"
Cohesion: 0.67
Nodes (3): enabled, message, after_constitution

### Community 82 - "Config After Implement"
Cohesion: 0.67
Nodes (3): enabled, message, after_implement

### Community 83 - "Config After Plan"
Cohesion: 0.67
Nodes (3): enabled, message, after_plan

### Community 84 - "Config After Specify"
Cohesion: 0.67
Nodes (3): enabled, message, after_specify

### Community 85 - "Config After Tasks"
Cohesion: 0.67
Nodes (3): enabled, message, after_tasks

### Community 86 - "Config After Issues"
Cohesion: 0.67
Nodes (3): enabled, message, after_taskstoissues

### Community 87 - "Config Before Analyze"
Cohesion: 0.67
Nodes (3): before_analyze, enabled, message

### Community 88 - "Config Before Checklist"
Cohesion: 0.67
Nodes (3): before_checklist, enabled, message

### Community 89 - "Config Before Clarify"
Cohesion: 0.67
Nodes (3): before_clarify, enabled, message

### Community 90 - "Config Before Implement"
Cohesion: 0.67
Nodes (3): before_implement, enabled, message

### Community 91 - "Config Before Plan"
Cohesion: 0.67
Nodes (3): before_plan, enabled, message

### Community 92 - "Config Before Tasks"
Cohesion: 0.67
Nodes (3): before_tasks, enabled, message

### Community 93 - "Config Before Issues"
Cohesion: 0.67
Nodes (3): before_taskstoissues, enabled, message

## Knowledge Gaps
- **19 isolated node(s):** `initialize-repo.sh`, `Ignore File Verification`, `HookExecutor`, `specify extension add/disable/enable git`, `GIT_BRANCH_NAME Override` (+14 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 485 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **9 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `hooks` connect `Extension Settings` to `Before Constitution Hook`, `Before Implement Hook`, `Before Plan Hook`, `Before Specify Hook`, `Before Tasks Hook`, `Before Issues Hook`, `After Analyze Hook`, `After Checklist Hook`, `After Clarify Hook`, `After Constitution Hook`, `After Implement Hook`, `After Plan Hook`, `After Specify Hook`, `After Tasks Hook`, `After Issues Hook`, `Before Analyze Hook`, `Before Checklist Hook`, `Before Clarify Hook`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Are the 10 inferred relationships involving `ConfigLoader` (e.g. with `DnsServer` and `DnsView`) actually correct?**
  _`ConfigLoader` has 10 INFERRED edges - model-reasoned connections that need verification._
- **What connects `initialize-repo.sh`, `Ignore File Verification`, `HookExecutor` to the rest of the system?**
  _19 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Spec Quality Gates` be split into smaller, more focused modules?**
  _Cohesion score 0.060240963855421686 - nodes in this community are weakly interconnected._
- **Why does `hooks` connect `Extension Hook Registry` to `Git Extension Manifest`, `Manifest After Analyze`, `Manifest After Checklist`, `Manifest After Clarify`, `Manifest After Constitution`, `Manifest After Implement`, `Manifest After Plan`, `Manifest After Specify`, `Manifest After Tasks`, `Manifest After Issues`, `Manifest Before Analyze`, `Manifest Before Checklist`, `Manifest Before Clarify`, `Manifest Before Implement`, `Manifest Before Plan`, `Manifest Before Tasks`, `Manifest Before Issues`?**
  _High betweenness centrality (0.014) - this node is a cross-community bridge._
- **Are the 8 inferred relationships involving `MSConfigLoader` (e.g. with `DnsServer` and `DnsView`) actually correct?**
  _`MSConfigLoader` has 8 INFERRED edges - model-reasoned connections that need verification._
- **Should `Git Auto-Commit Python` be split into smaller, more focused modules?**
  _Cohesion score 0.06915113871635611 - nodes in this community are weakly interconnected._