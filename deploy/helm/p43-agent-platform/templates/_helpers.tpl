{{- define "p43.labels" -}}
app.kubernetes.io/part-of: p43-agent-platform
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}
