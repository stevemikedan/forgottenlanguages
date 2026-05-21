from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.models import Stone
from app.schemas.schemas import StoneCreate, StoneOut

router = APIRouter()


@router.get("", response_model=list[StoneOut])
def list_stones(db: Session = Depends(get_db)):
    return db.query(Stone).all()


@router.post("", response_model=StoneOut)
def create_stone(stone: StoneCreate, db: Session = Depends(get_db)):
    new_stone = Stone(**stone.model_dump())
    db.add(new_stone)
    db.commit()
    db.refresh(new_stone)
    return new_stone


@router.get("/{stone_id}", response_model=StoneOut)
def get_stone(stone_id: int, db: Session = Depends(get_db)):
    stone = db.query(Stone).filter(Stone.id == stone_id).first()
    if not stone:
        raise HTTPException(status_code=404, detail="Stone not found")
    return stone


@router.delete("/{stone_id}")
def delete_stone(stone_id: int, db: Session = Depends(get_db)):
    stone = db.query(Stone).filter(Stone.id == stone_id).first()
    if not stone:
        raise HTTPException(status_code=404, detail="Stone not found")
    db.delete(stone)
    db.commit()
    return {"status": "deleted"}
