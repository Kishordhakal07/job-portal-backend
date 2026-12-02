from django.db import IntegrityError
from django.utils import timezone
from rest_framework import serializers

from accounts.models import JobSeekerProfile
from jobs.models import Job
from .models import Application


class ApplicationSerializer(serializers.ModelSerializer):
    job_title = serializers.CharField(source='job.title', read_only=True)
    company_name = serializers.CharField(source='job.company.company_name', read_only=True)
    job_status = serializers.CharField(source='job.status', read_only=True)

    class Meta:
        model = Application
        fields = [
            'id', 'job', 'job_title', 'company_name', 'job_status',
            'cover_letter', 'status', 'applied_at',
        ]
        read_only_fields = ['id', 'status', 'applied_at']

    def validate_job(self, job):
        if job.status != Job.Status.ACTIVE:
            raise serializers.ValidationError('This job is no longer accepting applications.')
        if job.due_date < timezone.localdate():
            raise serializers.ValidationError('The deadline for this job has passed.')
        return job

    def validate(self, attrs):
        user = self.context['request'].user
        if Application.objects.filter(job=attrs['job'], applicant__user=user).exists():
            raise serializers.ValidationError('You have already applied to this job.')
        return attrs

    def create(self, validated_data):
        user = self.context['request'].user
        applicant, _ = JobSeekerProfile.objects.get_or_create(user=user)
        try:
            return Application.objects.create(applicant=applicant, **validated_data)
        except IntegrityError:
            raise serializers.ValidationError('You have already applied to this job.')


class CompanyApplicationSerializer(serializers.ModelSerializer):
    applicant_email = serializers.EmailField(source='applicant.user.email', read_only=True)
    bio = serializers.CharField(source='applicant.bio', read_only=True)
    cv = serializers.FileField(source='applicant.cv', read_only=True)
    skills = serializers.SerializerMethodField()

    class Meta:
        model = Application
        fields = [
            'id', 'applicant_email', 'bio', 'skills', 'cv',
            'cover_letter', 'status', 'applied_at',
        ]

    def get_skills(self, obj):
        return [skill.name for skill in obj.applicant.skills.all()]