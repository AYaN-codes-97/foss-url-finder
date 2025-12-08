from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx
import asyncio
from typing import List, Dict, Optional
import json

app = FastAPI(title="FOSS URL Finder")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for debugging
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class SearchRequest(BaseModel):
    project_name: str
    version: Optional[str] = None

class Repository(BaseModel):
    name: str
    url: str
    type: str
    version: Optional[str] = None

class SearchResponse(BaseModel):
    project_name: str
    version: Optional[str]
    repositories: List[Repository]
    ai_analysis: Optional[str] = None

# Repository search functions
async def search_github(project_name: str, version: Optional[str] = None) -> List[Repository]:
    """Search GitHub for FOSS projects"""
    repos = []
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Search repositories
            url = f"https://api.github.com/search/repositories?q={project_name}+in:name+fork:true&sort=stars&order=desc&per_page=5"
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                for item in data.get('items', []):
                    repo_url = item['html_url']
                    
                    # Try to get release info if version specified
                    release_info = None
                    if version:
                        try:
                            releases_url = f"https://api.github.com/repos/{item['full_name']}/releases"
                            rel_response = await client.get(releases_url)
                            if rel_response.status_code == 200:
                                releases = rel_response.json()
                                for release in releases:
                                    if version in release['tag_name']:
                                        release_info = release['tag_name']
                                        repo_url = release['html_url']
                                        break
                        except:
                            pass
                    
                    repos.append(Repository(
                        name=item['full_name'],
                        url=repo_url,
                        type="GitHub",
                        version=release_info
                    ))
    except Exception as e:
        print(f"GitHub search error: {e}")
    
    return repos

async def search_gitlab(project_name: str, version: Optional[str] = None) -> List[Repository]:
    """Search GitLab for FOSS projects"""
    repos = []
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            url = f"https://gitlab.com/api/v4/projects?search={project_name}&order_by=stars&per_page=5"
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                for item in data:
                    repo_url = item['web_url']
                    
                    # Try to get tags if version specified
                    tag_info = None
                    if version:
                        try:
                            tags_url = f"https://gitlab.com/api/v4/projects/{item['id']}/repository/tags"
                            tag_response = await client.get(tags_url)
                            if tag_response.status_code == 200:
                                tags = tag_response.json()
                                for tag in tags:
                                    if version in tag['name']:
                                        tag_info = tag['name']
                                        break
                        except:
                            pass
                    
                    repos.append(Repository(
                        name=item['path_with_namespace'],
                        url=repo_url,
                        type="GitLab",
                        version=tag_info
                    ))
    except Exception as e:
        print(f"GitLab search error: {e}")
    
    return repos

async def search_sourceforge(project_name: str) -> List[Repository]:
    """Search SourceForge for FOSS projects"""
    repos = []
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            url = f"https://sourceforge.net/rest/search/?q={project_name}&limit=5"
            response = await client.get(url)
            
            if response.status_code == 200:
                data = response.json()
                for item in data.get('docs', []):
                    if item.get('type') == 'project':
                        repos.append(Repository(
                            name=item.get('title', ''),
                            url=item.get('url', ''),
                            type="SourceForge",
                            version=None
                        ))
    except Exception as e:
        print(f"SourceForge search error: {e}")
    
    return repos

async def get_ollama_analysis(project_name: str, version: Optional[str], repos: List[Repository]) -> str:
    """Get AI analysis from Ollama"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            prompt = f"""Analyze this FOSS project search:
Project: {project_name}
Version: {version or 'latest'}
Found {len(repos)} repositories across different platforms.

Provide a brief analysis:
1. Which repository seems most official/canonical?
2. Key differences between the found repositories
3. Recommendations for which to use

Keep it concise (3-4 sentences)."""

            response = await client.post(
                "http://localhost:11434/api/generate",
                json={
                    "model": "llama2",
                    "prompt": prompt,
                    "stream": False
                }
            )
            
            if response.status_code == 200:
                return response.json().get('response', 'No analysis available')
    except Exception as e:
        print(f"Ollama error: {e}")
        return "AI analysis unavailable (ensure Ollama is running)"

@app.get("/")
async def root():
    return {"message": "FOSS URL Finder API", "status": "running"}

@app.post("/search", response_model=SearchResponse)
async def search_foss(request: SearchRequest):
    """Search for FOSS project across multiple repositories"""
    
    # Run all searches concurrently
    github_task = search_github(request.project_name, request.version)
    gitlab_task = search_gitlab(request.project_name, request.version)
    sourceforge_task = search_sourceforge(request.project_name)
    
    github_repos, gitlab_repos, sourceforge_repos = await asyncio.gather(
        github_task, gitlab_task, sourceforge_task
    )
    
    all_repos = github_repos + gitlab_repos + sourceforge_repos
    
    if not all_repos:
        raise HTTPException(status_code=404, detail="No repositories found")
    
    # Get AI analysis
    ai_analysis = await get_ollama_analysis(request.project_name, request.version, all_repos)
    
    return SearchResponse(
        project_name=request.project_name,
        version=request.version,
        repositories=all_repos,
        ai_analysis=ai_analysis
    )

@app.get("/health")
async def health_check():
    """Check if Ollama is available"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get("http://localhost:11434/api/tags")
            return {"ollama": "connected", "models": response.json()}
    except:
        return {"ollama": "disconnected", "message": "Start Ollama with: ollama serve"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)