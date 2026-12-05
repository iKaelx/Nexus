from rest_framework import serializers

from .models import ResearchJob, ResearchSubtask


class ResearchSubtaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResearchSubtask
        fields = ('id', 'title', 'description', 'status', 'assigned_agent', 'created_at')


class ResearchJobSerializer(serializers.ModelSerializer):
    subtasks = ResearchSubtaskSerializer(many=True, read_only=True)

    class Meta:
        model = ResearchJob
        fields = (
            'id', 'query', 'instructions', 'depth', 'status', 'progress',
            'created_at', 'started_at', 'completed_at', 'error_message', 'subtasks',
        )
        read_only_fields = (
            'id', 'status', 'progress', 'created_at', 'started_at',
            'completed_at', 'error_message', 'subtasks',
        )

    def validate_query(self, value):
        query = value.strip()
        if not query:
            raise serializers.ValidationError('The research question cannot be empty.')
        return query

    def validate_depth(self, value):
        if value not in {'quick', 'standard', 'deep'}:
            raise serializers.ValidationError('Depth must be quick, standard, or deep.')
        return value
