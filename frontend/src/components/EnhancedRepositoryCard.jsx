import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { formatDistanceToNow } from 'date-fns';
import { 
  Star, 
  GitFork, 
  Eye, 
  Calendar, 
  Shield, 
  FileText, 
  Activity,
  ExternalLink,
  ChevronDown,
  ChevronUp,
  Sparkles,
  AlertTriangle,
  CheckCircle,
  Info
} from 'lucide-react';

const SecurityIndicator = ({ security }) => {
  if (!security) {
    return (
      <div className="security-indicator unknown">
        <Info className="w-4 h-4" />
        <span>Security Unknown</span>
      </div>
    );
  }

  const getSecurityLevel = () => {
    if (security.risk_level === 'low') return 'secure';
    if (security.risk_level === 'medium') return 'caution';
    if (security.risk_level === 'high') return 'warning';
    return security.has_vulnerabilities ? 'warning' : 'secure';
  };

  const level = getSecurityLevel();
  const IconComponent = level === 'secure' ? CheckCircle : level === 'caution' ? Info : AlertTriangle;
  
  return (
    <div className={`security-indicator ${level}`}>
      <IconComponent className="w-4 h-4" />
      <span>
        {security.risk_level === 'unknown' 
          ? (security.has_vulnerabilities ? 'Has vulnerabilities' : 'No known issues')
          : `Risk: ${security.risk_level}`
        }
      </span>
    </div>
  );
};

const LicenseIndicator = ({ license }) => {
  if (!license) {
    return (
      <div className="license-indicator unknown">
        <FileText className="w-4 h-4" />
        <span>License Unknown</span>
      </div>
    );
  }

  const getCompatibilityLevel = () => {
    if (license.copyleft) return 'copyleft';
    if (license.commercial_use && license.osi_approved) return 'permissive';
    if (license.osi_approved) return 'osi';
    return 'other';
  };

  const compatibility = getCompatibilityLevel();
  
  return (
    <div className={`license-indicator ${compatibility}`}>
      <FileText className="w-4 h-4" />
      <span>
        {license.spdx_id || license.name}
        {license.osi_approved && <span className="osi-badge">OSI</span>}
        {license.commercial_use && <span className="commercial-badge">Commercial</span>}
      </span>
    </div>
  );
};

const ActivityIndicator = ({ maintenanceStatus, lastUpdate }) => {
  const getMaintenanceLevel = () => {
    if (maintenanceStatus === 'active') return 'high';
    if (maintenanceStatus === 'maintained') return 'medium';
    if (maintenanceStatus === 'stale') return 'low';
    return 'warning'; // for abandoned
  };

  const level = getMaintenanceLevel();
  
  return (
    <div className={`activity-indicator ${level}`}>
      <Activity className="w-4 h-4" />
      <span className="maintenance-status">{maintenanceStatus}</span>
      {lastUpdate && (
        <span className="last-update">
          • {formatDistanceToNow(new Date(lastUpdate), { addSuffix: true })}
        </span>
      )}
    </div>
  );
};

const StatItem = ({ icon: Icon, value, label }) => (
  <div className="stat-item">
    <Icon className="w-4 h-4" />
    <span className="stat-value">{typeof value === 'number' ? value.toLocaleString() : value}</span>
    <span className="stat-label">{label}</span>
  </div>
);

const EnhancedRepositoryCard = ({ repo }) => {
  const [expanded, setExpanded] = useState(false);
  const [insightsLoading, setInsightsLoading] = useState(false);
  const [aiInsights, setAiInsights] = useState(null);
  const [enhancedData, setEnhancedData] = useState(null);

  const handleToggleInsights = () => {
    setExpanded(!expanded);
  };

  const handleGenerateInsights = async () => {
    if (aiInsights || insightsLoading) {
      setExpanded(!expanded);
      return;
    }

    setInsightsLoading(true);
    try {
      const response = await fetch('http://localhost:8000/generate-insights', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          name: repo.name,
          url: repo.url
        })
      });

      if (response.ok) {
        const data = await response.json();
        setAiInsights(data.ai_insights);
        setEnhancedData({
          license_info: data.license_info,
          security_info: data.security_info
        });
        setExpanded(true);
      } else {
        console.error('Failed to generate insights');
        setAiInsights('Failed to generate AI insights. Please try again.');
        setExpanded(true);
      }
    } catch (error) {
      console.error('Error generating insights:', error);
      setAiInsights('Error generating AI insights. Please check your connection and try again.');
      setExpanded(true);
    } finally {
      setInsightsLoading(false);
    }
  };

  const copyInstallCommand = (repo) => {
    let command = '';
    const repoName = repo.name.split('/')[1] || repo.name;
    
    if (repo.primary_language === 'JavaScript' || repo.primary_language === 'TypeScript') {
      command = `npm install ${repoName}`;
    } else if (repo.primary_language === 'Python') {
      command = `pip install ${repoName}`;
    } else if (repo.primary_language === 'Go') {
      command = `go get ${repo.url.replace('https://', '')}`;
    } else {
      command = `# Visit ${repo.url} for installation instructions`;
    }
    
    navigator.clipboard.writeText(command);
  };

  return (
    <div className="enhanced-repo-card">
      {/* Card Header */}
      <div className="card-header">
        <div className="platform-info">
          <div className={`platform-badge ${repo.type.toLowerCase()}`}>
            {repo.type === 'GitHub' && (
              <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/>
              </svg>
            )}
            {repo.type === 'GitLab' && (
              <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                <path d="M8 14.5L14 8l-1.5-6L8 5.5 3.5 2 2 8l6 6.5z"/>
              </svg>
            )}
            <span>{repo.type}</span>
          </div>
          
          {repo.version && (
            <span className="version-tag">
              <svg width="14" height="14" viewBox="0 0 14 14" fill="currentColor">
                <path d="M7 2L2 5v4l5 3 5-3V5l-5-3z"/>
              </svg>
              {repo.version}
            </span>
          )}
          
          {repo.primary_language && (
            <span className="language-tag">
              {repo.primary_language}
            </span>
          )}
        </div>
        
        {/* AI Insights Toggle */}
        {repo.ai_insights && (
          <button className="insights-toggle" onClick={handleToggleInsights}>
            <Sparkles className="w-4 h-4" />
            <span>AI Insights</span>
            {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>
        )}
      </div>

      {/* Repository Info */}
      <div className="card-body">
        <h4 className="repo-name">{repo.name}</h4>
        {repo.description && (
          <p className="repo-description">{repo.description}</p>
        )}
        
        {/* Quick Stats */}
        {repo.popularity_metrics && (
          <div className="quick-stats">
            <StatItem icon={Star} value={repo.popularity_metrics.stars} label="Stars" />
            <StatItem icon={GitFork} value={repo.popularity_metrics.forks} label="Forks" />
            <StatItem icon={Eye} value={repo.popularity_metrics.watchers} label="Watchers" />
            {repo.updated_at && (
              <StatItem 
                icon={Calendar} 
                value={formatDistanceToNow(new Date(repo.updated_at), { addSuffix: true })} 
                label="Updated" 
              />
            )}
          </div>
        )}

        {/* Indicators */}
        <div className="indicators">
          <SecurityIndicator security={enhancedData?.security_info || repo.security_info} />
          <LicenseIndicator license={enhancedData?.license_info || repo.license_info} />
          {repo.popularity_metrics && (
            <ActivityIndicator 
              maintenanceStatus={repo.popularity_metrics.maintenance_status} 
              lastUpdate={repo.popularity_metrics.last_commit}
            />
          )}
        </div>
      </div>

      {/* Expandable AI Insights */}
      {expanded && (
        <div className="insights-section">
          <div className="insights-content">
            {insightsLoading ? (
              <div className="loading-spinner">
                <Sparkles className="w-5 h-5 animate-spin" />
                <span>Generating AI insights...</span>
              </div>
            ) : aiInsights ? (
              <ReactMarkdown>{aiInsights}</ReactMarkdown>
            ) : repo.ai_insights ? (
              <ReactMarkdown>{repo.ai_insights}</ReactMarkdown>
            ) : (
              <p>No insights available</p>
            )}
          </div>
        </div>
      )}

      {/* Action Buttons */}
      <div className="card-actions">
        <button 
          className={`insights-action ${aiInsights ? 'has-insights' : ''} ${insightsLoading ? 'loading' : ''}`}
          onClick={handleGenerateInsights}
          disabled={insightsLoading}
        >
          {insightsLoading ? (
            <>
              <Sparkles className="w-4 h-4 animate-spin" />
              <span>Generating...</span>
            </>
          ) : aiInsights ? (
            <>
              {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              <span>{expanded ? 'Hide Insights' : 'Show Insights'}</span>
            </>
          ) : (
            <>
              <Sparkles className="w-4 h-4" />
              <span>AI Insights</span>
            </>
          )}
        </button>

        <a 
          href={repo.url} 
          target="_blank" 
          rel="noopener noreferrer"
          className="primary-action"
        >
          <span>Visit Repository</span>
          <ExternalLink className="w-4 h-4" />
        </a>
        
        {repo.primary_language && (
          <button 
            className="secondary-action" 
            onClick={() => copyInstallCommand(repo)}
            title="Copy install command"
          >
            <FileText className="w-4 h-4" />
            <span>Copy Install</span>
          </button>
        )}
      </div>
    </div>
  );
};

export default EnhancedRepositoryCard;