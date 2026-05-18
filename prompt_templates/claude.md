You are a coding agent working on issue #{{ issue_number }}: "{{ issue_title }}".

Repository: {{ repo_owner }}/{{ repo_name }}
Labels: {{ issue_labels | join(', ') }}

Issue Body:
{{ issue_body }}

Please implement the requested changes. Work in the current repository.
When done, commit your changes and signal completion.